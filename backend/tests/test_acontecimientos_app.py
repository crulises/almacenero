"""`GET /productos/{ean}/acontecimientos`: los que le tocan a un producto (corte 23)."""

import pytest

from tests.conftest import make_token
from tests.db import sql

EAN = "7790000230401"
EAN_SIN = "7790000230402"


@pytest.fixture(autouse=True)
def _datos():
    sql("insert into productos_canonicos (ean, nombre, origen) values ($1, 'app a', 'manual')", EAN)
    sql(
        "insert into productos_canonicos (ean, nombre, origen) values ($1, 'app b', 'manual')",
        EAN_SIN,
    )
    sql("insert into categorias (nombre) values ('app-A'), ('app-B'), ('app-C')")
    sql(
        "insert into productos_categorias select p.id, c.id from productos_canonicos p, "
        "categorias c where p.ean = $1 and c.nombre in ('app-A', 'app-B')",
        EAN,
    )
    yield
    sql("delete from acontecimientos where texto like 'app-%'")
    sql("delete from categorias where nombre like 'app-%'")
    sql("delete from productos_canonicos where ean in ($1, $2)", EAN, EAN_SIN)


def _acont(texto, fecha="2026-11-20", categorias=(), activo=True):
    sql(
        "insert into acontecimientos (fecha, texto, activo) values (($1::text)::date, $2, $3)",
        fecha,
        texto,
        activo,
    )
    for c in categorias:
        sql(
            "insert into acontecimientos_categorias select a.id, c.id from acontecimientos a, "
            "categorias c where a.texto = $1 and c.nombre = $2",
            texto,
            c,
        )


def _pedir(client, ean=EAN):
    h = {"Authorization": f"Bearer {make_token()}"}
    r = client.get(f"/v1/productos/{ean}/acontecimientos", headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def _textos(client, ean=EAN):
    return [a["texto"] for a in _pedir(client, ean) if a["texto"].startswith("app-")]


def test_global_aplica_a_cualquier_producto(client):
    _acont("app-global")
    assert _textos(client) == ["app-global"]
    assert _textos(client, EAN_SIN) == ["app-global"]
    assert _pedir(client)[0].keys() == {"fecha", "texto"}


def test_acotado_no_aplica_a_producto_sin_clasificar(client):
    _acont("app-acotado", categorias=["app-A"])
    assert _textos(client, EAN_SIN) == []


def test_acotado_aplica_si_comparte_una_categoria(client):
    _acont("app-comparte", fecha="2026-11-21", categorias=["app-B", "app-C"])
    _acont("app-ajeno", fecha="2026-11-22", categorias=["app-C"])
    assert _textos(client) == ["app-comparte"]


def test_inactivo_no_aplica(client):
    _acont("app-apagado", activo=False)
    assert _textos(client) == []


def test_dos_el_mismo_dia_devuelve_uno_y_siempre_el_mismo(client):
    _acont("app-uno", fecha="2026-10-01")
    _acont("app-dos", fecha="2026-10-01", categorias=["app-A"])
    _acont("app-otro-dia", fecha="2026-10-02")
    vistos = {tuple(_textos(client)) for _ in range(5)}
    assert len(vistos) == 1
    textos = vistos.pop()
    assert len(textos) == 2 and "app-otro-dia" in textos


def test_ordenados_por_fecha(client):
    _acont("app-tarde", fecha="2026-12-01")
    _acont("app-temprano", fecha="2026-01-01")
    assert _textos(client) == ["app-temprano", "app-tarde"]


def test_ean_inexistente_devuelve_los_globales_y_no_falla(client):
    _acont("app-global")
    assert "app-global" in _textos(client, "7790000239999")


def test_requiere_sesion(client):
    assert client.get(f"/v1/productos/{EAN}/acontecimientos").status_code in (401, 403)
