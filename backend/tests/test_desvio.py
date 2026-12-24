"""Aviso por desvío: un precio muy distinto del último del local pide confirmación."""

import pytest

from tests import misiones_utiles as m
from tests.conftest import make_token
from tests.db import cuerpo_carga, hacer_admin


@pytest.fixture
def admin(client):
    h = {"Authorization": f"Bearer {make_token()}"}
    hacer_admin(client.get("/v1/me", headers=h).json()["id"])
    return h


@pytest.fixture(autouse=True)
def _limpio():
    m.limpiar()
    yield
    m.limpiar()


def _escenario(client, *anteriores):
    """Un local con esos precios (del más viejo al más nuevo); devuelve (local, ean, headers)."""
    loc, e = m.local(), m.producto(1)
    uid, h = m.usuario(client)
    for i, valor in enumerate(anteriores):
        m.precio(e, loc, valor, uid=uid, hace_dias=len(anteriores) - i)
    return loc, e, h


def _cargar(client, loc, e, h, valor, **extra):
    extra.setdefault("confirmar_desvio", False)
    return client.post("/v1/precios", headers=h, json=cuerpo_carga(loc, e, valor, **extra))


def test_un_cero_de_mas_pide_confirmacion_y_no_guarda(client):
    loc, e, h = _escenario(client, "1200")
    r = _cargar(client, loc, e, h, "12000")
    assert r.status_code == 422
    d = r.json()["detail"]
    assert (d["codigo"], d["anterior"]) == ("precio_desviado", "1200.00")
    vigente = client.get(f"/v1/productos/{e}/precios/vigentes", headers=h).json()[0]
    assert vigente["precio"] == "1200.00"


def test_confirmado_se_guarda(client):
    loc, e, h = _escenario(client, "1200")
    assert _cargar(client, loc, e, h, "12000", confirmar_desvio=True).status_code == 201


def test_hasta_el_porcentaje_y_sin_precio_anterior_no_avisa(client):
    loc, e, h = _escenario(client, "100")
    assert _cargar(client, loc, e, h, "150").status_code == 201
    assert _cargar(client, loc, m.producto(2), h, "99999").status_code == 201


def test_tambien_avisa_una_bajada_fuerte(client):
    loc, e, h = _escenario(client, "100")
    assert _cargar(client, loc, e, h, "40").status_code == 422


def test_el_porcentaje_sale_de_la_config_y_cero_lo_apaga(client, config_temporal):
    loc, e, h = _escenario(client, "100")
    config_temporal("desvio_porcentaje", "10")
    assert _cargar(client, loc, e, h, "115").status_code == 422
    config_temporal("desvio_porcentaje", "0")
    assert _cargar(client, loc, e, h, "900").status_code == 201


def test_por_desviaciones_estandar(client, config_temporal):
    config_temporal("desvio_modo", '"desviaciones"')
    config_temporal("desvio_desviaciones", "2")
    # media 100, desvío muestral 10: hasta 120 pasa
    loc, e, h = _escenario(client, "90", "100", "110")
    assert _cargar(client, loc, e, h, "125").status_code == 422
    assert _cargar(client, loc, e, h, "119").status_code == 201


def test_sin_muestra_suficiente_usa_el_porcentaje(client, config_temporal):
    config_temporal("desvio_modo", '"desviaciones"')
    loc, e, h = _escenario(client, "100", "100", "100")  # sin dispersión
    assert _cargar(client, loc, e, h, "110").status_code == 201
    assert _cargar(client, loc, e, h, "900").status_code == 422


def test_el_panel_solo_acepta_los_dos_modos(client, admin):
    r = client.put("/v1/admin/config/desvio_modo", headers=admin, json={"valor": "azar"})
    assert r.status_code == 422
