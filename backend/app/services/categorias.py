"""Categorías del catálogo (= rubros): ABM del panel (corte 23).

Plana, sin árbol. Un producto puede tener varias (`productos_categorias`). Una categoría
que acota acontecimientos no se borra: volvería globales a esos acontecimientos sin aviso.
"""

from uuid import UUID

import asyncpg
from fastapi import HTTPException

from app.services import auditoria

_SALIDA = """
    select c.id, c.nombre, c.prioridad_mision,
           (select count(*) from productos_categorias pc where pc.categoria_id = c.id) as productos,
           (select count(*) from acontecimientos_categorias ac
             where ac.categoria_id = c.id) as acontecimientos
    from categorias c
"""


def _limpiar(nombre: str) -> str:
    n = nombre.strip()
    if not 1 <= len(n) <= 60:
        raise HTTPException(422, "el nombre tiene que tener entre 1 y 60 caracteres")
    return n


async def listar(pool: asyncpg.Pool) -> list[asyncpg.Record]:
    return await pool.fetch(_SALIDA + " order by lower(c.nombre)")


async def _una(conn: asyncpg.Connection, categoria_id: UUID) -> asyncpg.Record:
    r = await conn.fetchrow(_SALIDA + " where c.id = $1", categoria_id)
    if r is None:
        raise HTTPException(404, "la categoría no existe")
    return r


async def crear(pool: asyncpg.Pool, admin_id: UUID, nombre: str) -> asyncpg.Record:
    n = _limpiar(nombre)
    async with pool.acquire() as conn, conn.transaction():
        try:
            cid = await conn.fetchval("insert into categorias (nombre) values ($1) returning id", n)
        except asyncpg.UniqueViolationError:
            raise HTTPException(409, "ya hay una categoría con ese nombre") from None
        await auditoria.registrar(
            conn, admin_id, "categoria.crear", "categoria", cid, None, {"nombre": n}
        )
        return await _una(conn, cid)


async def renombrar(
    pool: asyncpg.Pool, admin_id: UUID, categoria_id: UUID, nombre: str
) -> asyncpg.Record:
    n = _limpiar(nombre)
    async with pool.acquire() as conn, conn.transaction():
        antes = await _una(conn, categoria_id)
        try:
            await conn.execute("update categorias set nombre = $2 where id = $1", categoria_id, n)
        except asyncpg.UniqueViolationError:
            raise HTTPException(409, "ya hay una categoría con ese nombre") from None
        await auditoria.registrar(
            conn, admin_id, "categoria.renombrar", "categoria", categoria_id,
            {"nombre": antes["nombre"]}, {"nombre": n},
        )  # fmt: skip
        return await _una(conn, categoria_id)


async def cambiar_prioridad(
    pool: asyncpg.Pool, admin_id: UUID, categoria_id: UUID, prioridad: float
) -> asyncpg.Record:
    """Multiplicador del puntaje de las misiones para los productos de esta categoría."""
    if prioridad <= 0:
        raise HTTPException(422, "la prioridad tiene que ser mayor que cero")
    async with pool.acquire() as conn, conn.transaction():
        antes = await _una(conn, categoria_id)
        await conn.execute(
            "update categorias set prioridad_mision = $2 where id = $1", categoria_id, prioridad
        )
        await auditoria.registrar(
            conn, admin_id, "categoria.prioridad", "categoria", categoria_id,
            {"prioridad_mision": float(antes["prioridad_mision"])}, {"prioridad_mision": prioridad},
        )  # fmt: skip
        return await _una(conn, categoria_id)


async def borrar(pool: asyncpg.Pool, admin_id: UUID, categoria_id: UUID) -> None:
    async with pool.acquire() as conn, conn.transaction():
        antes = await _una(conn, categoria_id)
        if antes["acontecimientos"]:
            n = antes["acontecimientos"]
            raise HTTPException(
                409,
                f"la categoría acota {n} acontecimiento{'s' if n != 1 else ''}: "
                "sacala de ahí antes de borrarla",
            )
        try:
            await conn.execute("delete from categorias where id = $1", categoria_id)
        except asyncpg.ForeignKeyViolationError:
            # Alguien acotó un acontecimiento a esta categoría entre el chequeo y el borrado.
            raise HTTPException(
                409, "la categoría acaba de quedar acotando un acontecimiento: no se borra"
            ) from None
        await auditoria.registrar(
            conn, admin_id, "categoria.borrar", "categoria", categoria_id,
            {"nombre": antes["nombre"], "productos": antes["productos"]}, None,
        )  # fmt: skip


async def productos(
    pool: asyncpg.Pool, categoria_id: UUID, limit: int, offset: int
) -> tuple[int, list[asyncpg.Record]]:
    async with pool.acquire() as conn:
        await _una(conn, categoria_id)
        total = await conn.fetchval(
            "select count(*) from productos_categorias where categoria_id = $1", categoria_id
        )
        rows = await conn.fetch(
            """
            select p.ean, p.nombre, p.marca
            from productos_categorias pc join productos_canonicos p on p.id = pc.producto_id
            where pc.categoria_id = $1
            order by p.nombre, p.ean
            limit $2 offset $3
            """,
            categoria_id,
            limit,
            offset,
        )
    return total, rows


async def de_producto(conn: asyncpg.Connection | asyncpg.Pool, producto_id: UUID) -> list[dict]:
    rows = await conn.fetch(
        """
        select c.id, c.nombre
        from productos_categorias pc join categorias c on c.id = pc.categoria_id
        where pc.producto_id = $1 order by lower(c.nombre)
        """,
        producto_id,
    )
    return [dict(r) for r in rows]


async def asignar_a_producto(
    pool: asyncpg.Pool, admin_id: UUID, producto_id: UUID, ids: list[UUID]
) -> list[dict]:
    """Reemplaza las categorías de un producto (vacío = sin categorías), con rastro."""
    ids = list(dict.fromkeys(ids))
    async with pool.acquire() as conn, conn.transaction():
        if not await conn.fetchval("select 1 from productos_canonicos where id = $1", producto_id):
            raise HTTPException(404, "producto no encontrado")
        if ids and await conn.fetchval(
            "select count(*) from categorias where id = any($1)", ids
        ) != len(ids):
            raise HTTPException(422, "categoría inexistente")
        antes = await de_producto(conn, producto_id)
        await conn.execute("delete from productos_categorias where producto_id = $1", producto_id)
        if ids:
            await conn.execute(
                "insert into productos_categorias select $1, unnest($2::uuid[])", producto_id, ids
            )
        despues = await de_producto(conn, producto_id)
        await auditoria.registrar(
            conn, admin_id, "producto.categorias", "producto", producto_id,
            {"categorias": [c["nombre"] for c in antes]},
            {"categorias": [c["nombre"] for c in despues]},
        )  # fmt: skip
        return despues


async def agregar_a_producto(
    conn: asyncpg.Connection, producto_id: UUID, ids: list[UUID]
) -> list[str]:
    """Suma categorías a un producto SIN tocar las que ya tiene (alta, sugerencia aprobada).
    No audita: quien llama lo anota en su propio registro. -> nombres de las agregadas.
    Una categoría inexistente es un 422."""
    ids = list(dict.fromkeys(ids))
    if not ids:
        return []
    if await conn.fetchval("select count(*) from categorias where id = any($1)", ids) != len(ids):
        raise HTTPException(422, "categoría inexistente")
    nuevas = await conn.fetch(
        "insert into productos_categorias (producto_id, categoria_id) "
        "select $1, unnest($2::uuid[]) on conflict do nothing returning categoria_id",
        producto_id,
        ids,
    )
    nombres = [
        r["nombre"]
        for r in await conn.fetch(
            "select nombre from categorias where id = any($1) order by lower(nombre)",
            [n["categoria_id"] for n in nuevas],
        )
    ]
    return nombres
