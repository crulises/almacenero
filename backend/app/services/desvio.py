"""¿El precio que se está cargando se aleja demasiado de lo cargado en ese local?

No bloquea: la app pregunta antes de guardar (un cero de más es el caso típico). El criterio es
configurable: un porcentaje contra el último precio, o desviaciones estándar contra los últimos.
"""

from decimal import Decimal
from statistics import mean, stdev
from uuid import UUID

import asyncpg

from app.services import config

MODOS = ("porcentaje", "desviaciones")
# shortcut: muestra fija; con inflación fuerte, precios más viejos ensanchan la dispersión.
MUESTRA, MUESTRA_MINIMA = 10, 3


async def ultimo_si_se_desvia(
    conn: asyncpg.Connection, producto_id: UUID, local_id: UUID, valor: Decimal
) -> Decimal | None:
    """El último precio del local si `valor` se desvía de más; `None` si no hay que preguntar."""
    filas = await conn.fetch(
        "select precio from precios where producto_canonico_id = $1 and local_id = $2 "
        "order by fecha desc, created_at desc, id desc limit $3",
        producto_id,
        local_id,
        MUESTRA,
    )
    if not filas:
        return None
    previos = [f["precio"] for f in filas]
    ultimo = previos[0]
    # Sin muestra o sin dispersión no hay desviación estándar que medir: rige el porcentaje.
    if (
        await config.leer(conn, "desvio_modo") == "desviaciones"
        and len(previos) >= MUESTRA_MINIMA
        and (dispersion := stdev(previos)) > 0
    ):
        veces = Decimal(str(await config.leer(conn, "desvio_desviaciones")))
        if veces == 0:
            return None
        return ultimo if abs(valor - mean(previos)) > veces * dispersion else None
    porcentaje = Decimal(str(await config.leer(conn, "desvio_porcentaje")))
    if porcentaje == 0:
        return None
    return ultimo if abs(valor - ultimo) * 100 > porcentaje * ultimo else None
