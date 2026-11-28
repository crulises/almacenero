"""Categoría de prueba del corte 23: asigna «Lácteos y refrigerados» a los quesos del catálogo.

    python -m app.categoria_quesos [--aplicar]      (o: make categoria-quesos [APLICAR=1])

Es una **prueba**, no la clasificación del catálogo (corte 25): sirve para ver un
acontecimiento acotado funcionando de punta a punta. Solo inserta (nunca borra ni modifica
productos) y es idempotente. Sin `--aplicar` es un simulacro: cuenta y no escribe.
"""

import argparse
import asyncio

import asyncpg

from app.config import get_settings

CATEGORIA = "Lácteos y refrigerados"

# Productos cuyo nombre EMPIEZA con «queso» (sin distinguir mayúsculas ni acentos): «Queso
# Crema», «Queso Rallado»… Con «contiene queso» entrarían ravioles, snacks y milanesas (medido:
# 1494 contra 920). Sin los descartados (la app los trata como «no encontrados»).
_QUESOS = """
    from productos_canonicos p
    where unaccent(lower(p.nombre)) ~ '^queso'
      and p.estado_calidad is distinct from 'descartado'
"""


async def asignar(conn: asyncpg.Connection, aplicar: bool) -> tuple[int, int]:
    """Devuelve `(candidatos, nuevos)`: los quesos y los que todavía no tenían la categoría."""
    categoria_id = await conn.fetchval("select id from categorias where nombre = $1", CATEGORIA)
    if categoria_id is None:
        raise SystemExit(f"No existe la categoría «{CATEGORIA}» (¿corriste `make migrate`?)")
    candidatos = await conn.fetchval("select count(*) " + _QUESOS)
    nuevos = await conn.fetchval(
        "select count(*) " + _QUESOS + " and not exists (select 1 from productos_categorias pc"
        "  where pc.producto_id = p.id and pc.categoria_id = $1)",
        categoria_id,
    )
    if aplicar and nuevos:
        await conn.execute(
            "insert into productos_categorias (producto_id, categoria_id) "
            "select p.id, $1 " + _QUESOS + " on conflict do nothing",
            categoria_id,
        )
    return candidatos, nuevos


async def _main(aplicar: bool) -> None:
    conn = await asyncpg.connect(get_settings().database_url)
    try:
        async with conn.transaction():
            candidatos, nuevos = await asignar(conn, aplicar)
    finally:
        await conn.close()
    modo = "aplicado" if aplicar else "simulacro, no se escribió nada"
    print(f"{candidatos} quesos en el catálogo; {nuevos} sin la categoría «{CATEGORIA}» ({modo}).")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--aplicar", action="store_true", help="escribe (por defecto, simulacro)")
    asyncio.run(_main(ap.parse_args().aplicar))


if __name__ == "__main__":
    main()
