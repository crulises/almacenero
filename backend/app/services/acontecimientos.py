"""Acontecimientos: hechos con fecha que la app dibuja en el gráfico del historial (corte 23).

Globales (sin categorías) o acotados (a una o varias categorías). Ver
docs/superpowers/specs/2026-11-28-acontecimientos-design.md.
"""

import json
from datetime import date
from uuid import UUID

import asyncpg
from fastapi import HTTPException

from app.services import auditoria

_SALIDA = """
    select a.id, a.fecha, a.texto, a.activo,
           coalesce((select jsonb_agg(jsonb_build_object('id', c.id, 'nombre', c.nombre)
                                      order by lower(c.nombre))
                     from acontecimientos_categorias ac join categorias c on c.id = ac.categoria_id
                     where ac.acontecimiento_id = a.id), '[]'::jsonb) as categorias
    from acontecimientos a
"""


def _fila(r: asyncpg.Record) -> dict:
    d = dict(r)
    if isinstance(d["categorias"], str):
        d["categorias"] = json.loads(d["categorias"])
    return d


def _texto(texto: str) -> str:
    t = texto.strip()
    if not 1 <= len(t) <= 120:
        raise HTTPException(422, "el texto tiene que tener entre 1 y 120 caracteres")
    return t


async def _verificar_categorias(conn: asyncpg.Connection, ids: list[UUID]) -> list[UUID]:
    ids = list(dict.fromkeys(ids))
    if ids:
        n = await conn.fetchval("select count(*) from categorias where id = any($1)", ids)
        if n != len(ids):
            raise HTTPException(422, "categoría inexistente")
    return ids


async def _poner_categorias(conn: asyncpg.Connection, aid: UUID, ids: list[UUID]) -> None:
    await conn.execute("delete from acontecimientos_categorias where acontecimiento_id = $1", aid)
    if ids:
        await conn.execute(
            "insert into acontecimientos_categorias select $1, unnest($2::uuid[])", aid, ids
        )


async def _uno(conn: asyncpg.Connection, aid: UUID) -> dict:
    r = await conn.fetchrow(_SALIDA + " where a.id = $1", aid)
    if r is None:
        raise HTTPException(404, "el acontecimiento no existe")
    return _fila(r)


async def listar(pool: asyncpg.Pool) -> list[dict]:
    rows = await pool.fetch(_SALIDA + " order by a.fecha desc, a.creado_en desc")
    return [_fila(r) for r in rows]


async def crear(
    pool: asyncpg.Pool,
    admin_id: UUID,
    fecha: date,
    texto: str,
    activo: bool,
    categoria_ids: list[UUID],
) -> dict:
    t = _texto(texto)
    async with pool.acquire() as conn, conn.transaction():
        ids = await _verificar_categorias(conn, categoria_ids)
        aid = await conn.fetchval(
            "insert into acontecimientos (fecha, texto, activo, creado_por) "
            "values ($1, $2, $3, $4) returning id",
            fecha,
            t,
            activo,
            admin_id,
        )
        await _poner_categorias(conn, aid, ids)
        despues = await _uno(conn, aid)
        await auditoria.registrar(
            conn, admin_id, "acontecimiento.crear", "acontecimiento", aid, None, despues
        )
        return despues


async def editar(pool: asyncpg.Pool, admin_id: UUID, aid: UUID, cambios: dict) -> dict:
    """`cambios`: solo los campos que vinieron; un `null` explícito es «no tocar»."""
    cambios = {k: v for k, v in cambios.items() if v is not None}
    async with pool.acquire() as conn, conn.transaction():
        antes = await _uno(conn, aid)
        if "texto" in cambios:
            cambios["texto"] = _texto(cambios["texto"])
        if "categoria_ids" in cambios:
            ids = await _verificar_categorias(conn, cambios.pop("categoria_ids"))
            await _poner_categorias(conn, aid, ids)
        for campo in ("fecha", "texto", "activo"):
            if campo in cambios:
                await conn.execute(
                    f"update acontecimientos set {campo} = $2 where id = $1",  # noqa: S608
                    aid,
                    cambios[campo],
                )
        await conn.execute("update acontecimientos set actualizado_en = now() where id = $1", aid)
        despues = await _uno(conn, aid)
        await auditoria.registrar(
            conn, admin_id, "acontecimiento.editar", "acontecimiento", aid, antes, despues
        )
        return despues


async def borrar(pool: asyncpg.Pool, admin_id: UUID, aid: UUID) -> None:
    async with pool.acquire() as conn, conn.transaction():
        antes = await _uno(conn, aid)
        await conn.execute("delete from acontecimientos where id = $1", aid)
        await auditoria.registrar(
            conn, admin_id, "acontecimiento.borrar", "acontecimiento", aid, antes, None
        )


async def aplicables(pool: asyncpg.Pool, ean: str) -> list[asyncpg.Record]:
    """Los acontecimientos que le tocan a un producto, para dibujarlos en su gráfico.

    Activo y (global o con alguna categoría en común con el producto). Un acotado no le toca
    a un producto sin clasificar: mostrarlo sugeriría una causa que no se sabe si aplica.
    Como mucho uno por día; el elegido es estable (hash de id y fecha), no cambia entre pedidos.
    """
    return await pool.fetch(
        """
        select distinct on (a.fecha) a.fecha, a.texto
        from acontecimientos a
        where a.activo
          and (
            not exists (select 1 from acontecimientos_categorias ac
                        where ac.acontecimiento_id = a.id)
            or exists (select 1
                       from acontecimientos_categorias ac
                       join productos_categorias pc on pc.categoria_id = ac.categoria_id
                       join productos_canonicos p on p.id = pc.producto_id
                       where ac.acontecimiento_id = a.id and p.ean = $1)
          )
        order by a.fecha, md5(a.id::text || a.fecha::text)
        """,
        ean,
    )
