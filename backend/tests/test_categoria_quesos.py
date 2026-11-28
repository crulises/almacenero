"""`app.categoria_quesos`: la categoría de prueba del corte 23."""

import asyncio

import asyncpg
import pytest

from app.categoria_quesos import CATEGORIA, asignar
from app.config import get_settings
from tests.db import fila, sql

EANS = {
    "7790000230501": ("Queso Cremoso La Paulina", None),
    "7790000230502": ("QUESO RALLADO 40 G", None),
    "7790000230503": ("Fideos Tallarín", None),
    "7790000230505": ("Ravioles 4 Quesos", None),
    "7790000230504": ("Queso descartado", "descartado"),
}


@pytest.fixture(autouse=True)
def _datos():
    for ean, (nombre, estado) in EANS.items():
        sql(
            "insert into productos_canonicos (ean, nombre, origen) values ($1, $2, 'manual')",
            ean,
            nombre,
        )
        if estado:
            sql(
                "update productos_canonicos set estado_calidad = $2, calidad = 0 where ean = $1",
                ean,
                estado,
            )
    yield
    sql("delete from productos_canonicos where ean like '77900002305%'")


def _correr(aplicar):
    async def run():
        conn = await asyncpg.connect(get_settings().database_url)
        try:
            async with conn.transaction():
                return await asignar(conn, aplicar)
        finally:
            await conn.close()

    return asyncio.run(run())


def _con_categoria():
    return fila(
        "select count(*) as n from productos_categorias pc "
        "join productos_canonicos p on p.id = pc.producto_id "
        "join categorias c on c.id = pc.categoria_id "
        "where c.nombre = $1 and p.ean like '77900002305%'",
        CATEGORIA,
    )["n"]


def test_simulacro_cuenta_y_no_escribe():
    candidatos, nuevos = _correr(False)
    assert candidatos >= 2 and nuevos >= 2
    assert _con_categoria() == 0


def test_aplicar_asigna_y_es_idempotente():
    _correr(True)
    assert _con_categoria() == 2  # el cremoso y el rallado; no el fideo ni el descartado
    _, nuevos = _correr(True)
    assert nuevos == 0 and _con_categoria() == 2


def test_no_toca_productos_que_solo_contienen_queso():
    _correr(True)
    assert (
        fila(
            "select count(*) as n from productos_categorias pc join productos_canonicos p "
            "on p.id = pc.producto_id where p.ean = '7790000230505'"
        )["n"]
        == 0
    )
    assert (
        fila(
            "select count(*) as n from productos_categorias pc join productos_canonicos p "
            "on p.id = pc.producto_id where p.ean = '7790000230503'"
        )["n"]
        == 0
    )


def test_ignora_descartados():
    _correr(True)
    assert (
        fila(
            "select count(*) as n from productos_categorias pc join productos_canonicos p "
            "on p.id = pc.producto_id where p.ean = '7790000230504'"
        )["n"]
        == 0
    )
