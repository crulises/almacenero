"""Esquema de acontecimientos y categorías (corte 23): integridad en Postgres."""

import asyncpg
import pytest

from tests.db import fila, sql

EAN = "7790000230001"


@pytest.fixture(autouse=True)
def _limpiar():
    yield
    sql("delete from acontecimientos where texto like 'esq-%'")
    sql("delete from categorias where nombre like 'esq-%'")
    sql("delete from productos_canonicos where ean = $1", EAN)


def test_categoria_nombre_unico_sin_distinguir_mayusculas():
    sql("insert into categorias (nombre) values ('esq-Lácteos')")
    with pytest.raises(asyncpg.UniqueViolationError):
        sql("insert into categorias (nombre) values ('ESQ-lácteos')")


def test_no_se_borra_categoria_que_acota_un_acontecimiento():
    sql("insert into categorias (nombre) values ('esq-Combustibles')")
    sql("insert into acontecimientos (fecha, texto) values ('2026-11-20', 'esq-suba')")
    sql(
        "insert into acontecimientos_categorias select a.id, c.id from acontecimientos a, "
        "categorias c where a.texto = 'esq-suba' and c.nombre = 'esq-Combustibles'"
    )
    with pytest.raises(asyncpg.ForeignKeyViolationError):
        sql("delete from categorias where nombre = 'esq-Combustibles'")


def test_borrar_producto_o_acontecimiento_limpia_sus_uniones():
    sql("insert into categorias (nombre) values ('esq-Uniones')")
    sql("insert into productos_canonicos (ean, nombre, origen) values ($1, 'esq p', 'manual')", EAN)
    sql(
        "insert into productos_categorias select p.id, c.id from productos_canonicos p, "
        "categorias c where p.ean = $1 and c.nombre = 'esq-Uniones'",
        EAN,
    )
    sql("insert into acontecimientos (fecha, texto) values ('2026-11-20', 'esq-uni')")
    sql(
        "insert into acontecimientos_categorias select a.id, c.id from acontecimientos a, "
        "categorias c where a.texto = 'esq-uni' and c.nombre = 'esq-Uniones'"
    )
    sql("delete from productos_canonicos where ean = $1", EAN)
    sql("delete from acontecimientos where texto = 'esq-uni'")
    assert fila("select count(*) as n from productos_categorias")["n"] == 0
    assert fila("select count(*) as n from acontecimientos_categorias")["n"] == 0


@pytest.mark.parametrize("texto", ["", "x" * 121])
def test_texto_vacio_o_de_121_caracteres_falla(texto):
    with pytest.raises(asyncpg.CheckViolationError):
        sql("insert into acontecimientos (fecha, texto) values ('2026-11-20', $1)", texto)


def test_categoria_de_prueba_existe():
    assert fila("select 1 as x from categorias where nombre = 'Lácteos y refrigerados'")
