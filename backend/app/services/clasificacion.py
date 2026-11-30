"""Asignar o quitar una categoría a muchos productos a la vez (corte 25).

Dos formas de elegir: una lista de EANs (pegados desde una planilla o marcados a mano) o «todos
los resultados» de un filtro del panel menos los EANs que se desmarcaron. Siempre es aditivo
(no toca las otras categorías del producto) e idempotente. Una sola fila de auditoría por
operación, no una por producto.
"""

from uuid import UUID

import asyncpg
from fastapi import HTTPException

from app.services import auditoria

MAX_EANS = 5000


def limpiar_eans(eans: list[str]) -> list[str]:
    """Sin espacios, sin vacíos ni repetidos (conserva el orden)."""
    return list(dict.fromkeys(e.strip() for e in eans if e and e.strip()))


async def _existe(conn: asyncpg.Connection, categoria_id: UUID) -> str:
    nombre = await conn.fetchval("select nombre from categorias where id = $1", categoria_id)
    if nombre is None:
        raise HTTPException(404, "la categoría no existe")
    return nombre


async def _aplicar(
    conn: asyncpg.Connection, categoria_id: UUID, objetivo_sql: str, args: list, quitar: bool
) -> int:
    """`objetivo_sql` es un `select p.id from productos_canonicos p …` con sus parámetros;
    la categoría va como último parámetro. -> filas que de verdad cambiaron."""
    cat = f"${len(args) + 1}"
    if quitar:
        sql = (
            f"with d as (delete from productos_categorias where categoria_id = {cat} "
            f"and producto_id in ({objetivo_sql}) returning 1) select count(*) from d"
        )
    else:
        sql = (
            "with i as (insert into productos_categorias (producto_id, categoria_id) "
            f"select o.id, {cat} from ({objetivo_sql}) o on conflict do nothing returning 1) "
            "select count(*) from i"
        )
    return await conn.fetchval(sql, *args, categoria_id)


async def por_eans(
    pool: asyncpg.Pool, admin_id: UUID, categoria_id: UUID, eans: list[str], quitar: bool
) -> dict:
    eans = limpiar_eans(eans)
    if not eans:
        raise HTTPException(422, "no hay ningún EAN")
    if len(eans) > MAX_EANS:
        raise HTTPException(422, f"son demasiados EAN: el máximo por vez es {MAX_EANS}")
    async with pool.acquire() as conn, conn.transaction():
        nombre = await _existe(conn, categoria_id)
        encontrados = {
            r["ean"]
            for r in await conn.fetch(
                "select ean from productos_canonicos where ean = any($1)", eans
            )
        }
        afectados = await _aplicar(
            conn, categoria_id, "select p.id from productos_canonicos p where p.ean = any($1)",
            [eans], quitar,
        )  # fmt: skip
        no_encontrados = [e for e in eans if e not in encontrados]
        salida = {
            "encontrados": len(encontrados),
            "afectados": afectados,
            "sin_cambio": len(encontrados) - afectados,
            "no_encontrados": no_encontrados,
        }
        await _auditar(conn, admin_id, categoria_id, nombre, quitar, "eans", salida, len(eans))
    return salida


async def por_filtro(
    pool: asyncpg.Pool,
    admin_id: UUID,
    categoria_id: UUID,
    condiciones: list[str],
    args: list,
    excluir_eans: list[str],
    quitar: bool,
    filtros: dict,
) -> dict:
    """`condiciones`/`args` salen de `filtros_catalogo.construir` (alias `p`)."""
    excluir = limpiar_eans(excluir_eans)
    if len(excluir) > MAX_EANS:
        raise HTTPException(422, f"son demasiados EAN excluidos: el máximo es {MAX_EANS}")
    condiciones = list(condiciones)
    args = list(args)
    if excluir:
        args.append(excluir)
        condiciones.append(f"not (p.ean = any(${len(args)}))")
    donde = ("where " + " and ".join(condiciones)) if condiciones else ""
    async with pool.acquire() as conn, conn.transaction():
        nombre = await _existe(conn, categoria_id)
        encontrados = await conn.fetchval(
            f"select count(*) from productos_canonicos p {donde}", *args
        )
        afectados = await _aplicar(
            conn, categoria_id, f"select p.id from productos_canonicos p {donde}", args, quitar
        )
        salida = {
            "encontrados": encontrados,
            "afectados": afectados,
            "sin_cambio": encontrados - afectados,
            "no_encontrados": [],
        }
        await _auditar(
            conn, admin_id, categoria_id, nombre, quitar, "query", salida, len(excluir), filtros
        )
    return salida


async def _auditar(
    conn, admin_id, categoria_id, nombre, quitar, modo, salida, extra, filtros=None
) -> None:
    despues = {
        "categoria": nombre,
        "modo": modo,
        "afectados": salida["afectados"],
        "encontrados": salida["encontrados"],
    }
    if modo == "eans":
        despues["eans_pedidos"] = extra
        despues["no_encontrados"] = len(salida["no_encontrados"])
    else:
        despues["excluidos"] = extra
        despues["filtros"] = filtros or {}
    await auditoria.registrar(
        conn, admin_id, "categoria.quitar_masa" if quitar else "categoria.asignar_masa",
        "categoria", categoria_id, None, despues,
    )  # fmt: skip
