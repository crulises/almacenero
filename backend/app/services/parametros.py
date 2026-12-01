"""Parámetros del normalizador editables desde el panel (corte 26): envases, marcas, abreviaturas.

La fuente de verdad es la base; el ETL los carga al conectarse (`etl/comun/parametros.py`).
Cada cambio deja su rastro en `auditoria_admin` y marca `parametros_estado.modificado_en`, que el
panel compara con la última «Renormalizar» aplicada para avisar que falta llevarlo al catálogo.
"""

import re
import unicodedata
from datetime import datetime
from typing import Any
from uuid import UUID

import asyncpg
from fastapi import HTTPException

from app.services import auditoria


def clave(texto: str) -> str:
    """Espejo de `etl.comun.parametros.clave` (el backend no importa el ETL): minúsculas, sin
    acentos ni signos. «Nestlé.» y «NESTLE» dan la misma clave."""
    s = unicodedata.normalize("NFKD", texto)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", s.lower())


# tabla -> (columnas editables, nombre para los mensajes)
_TABLAS = {
    "tipos_envase": ("nombre", "tipo de envase"),
    "envases_codigos": ("codigo, tipo_envase_id, en_nombre", "código de envase"),
    "marcas_alias": ("clave, alias, marca", "alias de marca"),
    "marcas_prioritarias": ("marca", "marca prioritaria"),
    "abreviaturas": ("token, expansion, contexto, ambigua", "abreviatura"),
}


def texto(valor: str | None, campo: str, maximo: int = 80, *, minusculas: bool = False) -> str:
    v = (valor or "").strip()
    if minusculas:
        v = v.lower()
    if not v:
        raise HTTPException(422, f"{campo}: no puede estar vacío")
    if len(v) > maximo:
        raise HTTPException(422, f"{campo}: máximo {maximo} caracteres")
    return v


def texto_opcional(valor: str | None, campo: str, maximo: int = 120) -> str | None:
    v = (valor or "").strip()
    return texto(v, campo, maximo) if v else None


async def _tocar(conn: asyncpg.Connection) -> None:
    await conn.execute("update parametros_estado set modificado_en = now() where id = 1")


async def _insertar(
    pool: asyncpg.Pool, admin_id: UUID, tabla: str, valores: dict[str, Any]
) -> dict[str, Any]:
    cols = list(valores)
    marcas = ", ".join(f"${i}" for i in range(1, len(cols) + 1))
    async with pool.acquire() as conn, conn.transaction():
        try:
            fila = await conn.fetchrow(
                f"insert into {tabla} ({', '.join(cols)}) values ({marcas}) returning *",
                *valores.values(),
            )
        except asyncpg.UniqueViolationError:
            raise HTTPException(409, f"ese {_TABLAS[tabla][1]} ya existe") from None
        except asyncpg.ForeignKeyViolationError:
            raise HTTPException(422, "el tipo de envase no existe") from None
        await auditoria.registrar(
            conn, admin_id, f"parametro.{tabla}.crear", "parametro", fila["id"], None, dict(fila)
        )
        await _tocar(conn)
        return dict(fila)


async def _modificar(
    pool: asyncpg.Pool, admin_id: UUID, tabla: str, id_: UUID, valores: dict[str, Any]
) -> dict[str, Any]:
    sets = ", ".join(f"{c} = ${i}" for i, c in enumerate(valores, start=2))
    async with pool.acquire() as conn, conn.transaction():
        antes = await conn.fetchrow(f"select * from {tabla} where id = $1 for update", id_)
        if antes is None:
            raise HTTPException(404, f"el {_TABLAS[tabla][1]} no existe")
        try:
            despues = await conn.fetchrow(
                f"update {tabla} set {sets} where id = $1 returning *", id_, *valores.values()
            )
        except asyncpg.UniqueViolationError:
            raise HTTPException(409, f"ese {_TABLAS[tabla][1]} ya existe") from None
        except asyncpg.ForeignKeyViolationError:
            raise HTTPException(422, "el tipo de envase no existe") from None
        await auditoria.registrar(
            conn,
            admin_id,
            f"parametro.{tabla}.editar",
            "parametro",
            id_,
            dict(antes),
            dict(despues),
        )
        await _tocar(conn)
        return dict(despues)


async def _borrar(pool: asyncpg.Pool, admin_id: UUID, tabla: str, id_: UUID) -> None:
    async with pool.acquire() as conn, conn.transaction():
        antes = await conn.fetchrow(f"delete from {tabla} where id = $1 returning *", id_)
        if antes is None:
            raise HTTPException(404, f"el {_TABLAS[tabla][1]} no existe")
        await auditoria.registrar(
            conn, admin_id, f"parametro.{tabla}.borrar", "parametro", id_, dict(antes), None
        )
        await _tocar(conn)


# ------------------------------------------------------------------- envases
async def listar_envases(pool: asyncpg.Pool) -> list[dict]:
    tipos = await pool.fetch(
        """
        select t.id, t.nombre,
               (select count(*) from productos_canonicos p
                 where lower(p.presentacion) = lower(t.nombre)) as productos
        from tipos_envase t order by lower(t.nombre)
        """
    )
    codigos = await pool.fetch(
        "select id, tipo_envase_id, codigo, en_nombre from envases_codigos order by codigo"
    )
    por_tipo: dict[UUID, list[dict]] = {}
    for c in codigos:
        por_tipo.setdefault(c["tipo_envase_id"], []).append(
            {"id": c["id"], "codigo": c["codigo"], "en_nombre": c["en_nombre"]}
        )
    return [{**dict(t), "codigos": por_tipo.get(t["id"], [])} for t in tipos]


async def nombres_de_envases(pool: asyncpg.Pool) -> list[str]:
    rows = await pool.fetch("select nombre from tipos_envase order by lower(nombre)")
    return [r["nombre"] for r in rows]


async def crear_tipo(pool: asyncpg.Pool, admin_id: UUID, nombre: str) -> asyncpg.Record:
    return await _insertar(pool, admin_id, "tipos_envase", {"nombre": texto(nombre, "nombre", 40)})


async def editar_tipo(pool: asyncpg.Pool, admin_id: UUID, id_: UUID, nombre: str):
    return await _modificar(
        pool, admin_id, "tipos_envase", id_, {"nombre": texto(nombre, "nombre", 40)}
    )


async def borrar_tipo(pool: asyncpg.Pool, admin_id: UUID, id_: UUID) -> None:
    await _borrar(pool, admin_id, "tipos_envase", id_)  # borra también sus códigos (cascade)


async def crear_codigo(
    pool: asyncpg.Pool, admin_id: UUID, tipo_id: UUID, codigo: str, en_nombre: int
) -> asyncpg.Record:
    return await _insertar(
        pool,
        admin_id,
        "envases_codigos",
        {
            "codigo": texto(codigo, "código", 30, minusculas=True),
            "tipo_envase_id": tipo_id,
            "en_nombre": en_nombre,
        },
    )


async def editar_codigo(
    pool: asyncpg.Pool, admin_id: UUID, id_: UUID, tipo_id: UUID, codigo: str, en_nombre: int
) -> asyncpg.Record:
    return await _modificar(
        pool,
        admin_id,
        "envases_codigos",
        id_,
        {
            "codigo": texto(codigo, "código", 30, minusculas=True),
            "tipo_envase_id": tipo_id,
            "en_nombre": en_nombre,
        },
    )


async def borrar_codigo(pool: asyncpg.Pool, admin_id: UUID, id_: UUID) -> None:
    await _borrar(pool, admin_id, "envases_codigos", id_)


# -------------------------------------------------------------------- marcas
async def listar_marcas(
    pool: asyncpg.Pool, q: str | None, limit: int, offset: int
) -> tuple[int, list[asyncpg.Record]]:
    patron = f"%{_escapar(q.strip())}%" if q and q.strip() else None
    donde = (
        "where $1::text is null or unaccent(alias) ilike unaccent($1) "
        "or unaccent(marca) ilike unaccent($1)"
    )
    total = await pool.fetchval(f"select count(*) from marcas_alias {donde}", patron)
    rows = await pool.fetch(
        f"select id, alias, marca from marcas_alias {donde} "
        "order by lower(marca), lower(alias) limit $2 offset $3",
        patron,
        limit,
        offset,
    )
    return total, rows


def _escapar(q: str) -> str:
    return q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _marca(alias: str, marca: str) -> dict[str, str]:
    a = texto(alias, "alias", 80)
    k = clave(a)
    if not k:
        raise HTTPException(422, "alias: tiene que tener letras o números")
    return {"clave": k, "alias": a, "marca": texto(marca, "marca", 80)}


async def crear_marca(pool: asyncpg.Pool, admin_id: UUID, alias: str, marca: str):
    return await _insertar(pool, admin_id, "marcas_alias", _marca(alias, marca))


async def editar_marca(pool: asyncpg.Pool, admin_id: UUID, id_: UUID, alias: str, marca: str):
    return await _modificar(pool, admin_id, "marcas_alias", id_, _marca(alias, marca))


async def borrar_marca(pool: asyncpg.Pool, admin_id: UUID, id_: UUID) -> None:
    await _borrar(pool, admin_id, "marcas_alias", id_)


async def listar_prioritarias(pool: asyncpg.Pool) -> list[asyncpg.Record]:
    return await pool.fetch("select id, marca from marcas_prioritarias order by lower(marca)")


async def crear_prioritaria(pool: asyncpg.Pool, admin_id: UUID, marca: str):
    return await _insertar(
        pool, admin_id, "marcas_prioritarias", {"marca": texto(marca, "marca", 80)}
    )


async def borrar_prioritaria(pool: asyncpg.Pool, admin_id: UUID, id_: UUID) -> None:
    await _borrar(pool, admin_id, "marcas_prioritarias", id_)


# -------------------------------------------------------------- abreviaturas
def _abreviatura(
    token: str, expansion: str | None, contexto: str | None, ambigua: bool
) -> dict[str, Any]:
    exp = texto_opcional(expansion, "expansión", 80)
    ctx = texto_opcional(contexto, "contexto", 200)
    if exp is None and not ambigua:
        raise HTTPException(422, "tiene que tener una expansión o estar marcada como ambigua")
    if ctx and exp is None:
        raise HTTPException(422, "el contexto solo tiene sentido si hay una expansión")
    return {
        "token": texto(token, "token", 40, minusculas=True),
        "expansion": exp,
        "contexto": ctx,
        "ambigua": ambigua,
    }


async def listar_abreviaturas(pool: asyncpg.Pool, q: str | None, tipo: str | None):
    patron = f"%{_escapar(q.strip())}%" if q and q.strip() else None
    return await pool.fetch(
        """
        select id, token, expansion, contexto, ambigua from abreviaturas
        where ($1::text is null or unaccent(token) ilike unaccent($1)
               or unaccent(expansion) ilike unaccent($1))
          and ($2::text is null
               or ($2 = 'inequivoca' and expansion is not null and contexto is null)
               or ($2 = 'contexto' and contexto is not null)
               or ($2 = 'ambigua' and ambigua))
        order by token
        """,
        patron,
        tipo,
    )


async def crear_abreviatura(pool, admin_id, token, expansion, contexto, ambigua):
    valores = _abreviatura(token, expansion, contexto, ambigua)
    return await _insertar(pool, admin_id, "abreviaturas", valores)


async def editar_abreviatura(pool, admin_id, id_, token, expansion, contexto, ambigua):
    valores = _abreviatura(token, expansion, contexto, ambigua)
    return await _modificar(pool, admin_id, "abreviaturas", id_, valores)


async def borrar_abreviatura(pool: asyncpg.Pool, admin_id: UUID, id_: UUID) -> None:
    await _borrar(pool, admin_id, "abreviaturas", id_)


# -------------------------------------------------------------------- estado
async def estado(pool: asyncpg.Pool) -> dict[str, Any]:
    """¿Hay cambios de parámetros que todavía no se aplicaron al catálogo?"""
    modificado: datetime | None = await pool.fetchval(
        "select modificado_en from parametros_estado where id = 1"
    )
    aplicado: datetime | None = await pool.fetchval(
        """
        select max(iniciado_en) from etl_ejecuciones
        where etl = 'catalogo_renormalizar' and estado = 'ok' and parametros @> '{"aplicar": true}'
        """
    )
    return {
        "modificado_en": modificado,
        "aplicado_en": aplicado,
        "pendiente": modificado is not None and (aplicado is None or modificado > aplicado),
    }
