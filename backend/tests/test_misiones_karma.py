"""Cumplir una misión y «Sigue igual» en POST /v1/precios (parte B)."""

import pytest

from tests import misiones_utiles as m
from tests.db import cuerpo_carga, fila

LAT, LNG = -34.6, -58.4


@pytest.fixture(autouse=True)
def _limpio():
    m.limpiar()
    yield
    m.limpiar()


def _escenario(client, productos=2, viejo_en_local=False):
    """Un local habilitado y `productos` candidatas; devuelve (local, uid, headers, eans)."""
    loc, otro = m.local(), m.local(lat=-30.0, lng=-60.0)
    uid, h = m.usuario(client)
    otros = [m.usuario(client)[0] for _ in range(3)]
    eans = []
    for n in range(1, productos + 1):
        e = m.producto(n)
        m.precio(e, otro, uid=otros[0])
        if viejo_en_local:
            m.precio(e, loc, uid=otros[0], hace_dias=30)
        for u in otros:
            m.escanear(u, e)
        eans.append(e)
    return loc, uid, h, eans


def _misiones(client, h):
    r = client.get("/v1/misiones", headers=h, params={"lat": LAT, "lng": LNG, "precision_m": 5})
    assert r.status_code == 200
    return r.json()["misiones"]


def _cargar(client, h, loc, ean, precio="150", **extra):
    return client.post("/v1/precios", headers=h, json=cuerpo_carga(loc, ean, precio, **extra))


def test_carga_con_mision_suma_bonus_de_sin_precio(client):
    loc, uid, h, _ = _escenario(client)
    mi = _misiones(client, h)[0]
    r = _cargar(client, h, loc, mi["ean"], mision_id=mi["id"])
    assert r.status_code == 201
    j = r.json()
    assert j["mision_cumplida"] is True
    assert j["karma_sumado"] == 1 + 5  # karma_por_carga + karma_mision_sin_precio
    resp = fila("select respuesta, karma from mision_respuestas where usuario_id = $1::uuid", uid)
    assert (resp["respuesta"], resp["karma"]) == ("cumplida", 5)
    assert fila("select count(*) n from mision_reservas where id = $1::uuid", mi["id"])["n"] == 0


def test_sigue_igual_copia_el_ultimo_precio_y_suma_1(client):
    loc, uid, h, _ = _escenario(client, viejo_en_local=True)
    mi = _misiones(client, h)[0]
    assert mi["tipo"] == "refrescar"
    cuerpo = cuerpo_carga(loc, mi["ean"], "1")
    del cuerpo["precio"]
    r = client.post("/v1/precios", headers=h, json={**cuerpo, "sigue_igual": True})
    assert r.status_code == 201
    assert r.json()["karma_sumado"] == 1  # solo karma_sigue_igual, no karma_por_carga
    nuevo = fila(
        "select p.precio::text, p.fecha > now() - interval '1 minute' as fresco "
        "from precios p join productos_canonicos c on c.id = p.producto_canonico_id "
        "where c.ean = $1 and p.user_id = $2::uuid",
        mi["ean"],
        uid,
    )
    assert nuevo["precio"] == "100.00" and nuevo["fresco"]


def test_sigue_igual_dentro_de_una_mision_de_refrescar_paga_solo_sigue_igual(client):
    loc, uid, h, _ = _escenario(client, viejo_en_local=True)
    mi = _misiones(client, h)[0]
    cuerpo = cuerpo_carga(loc, mi["ean"], "1")
    del cuerpo["precio"]
    r = client.post(
        "/v1/precios", headers=h, json={**cuerpo, "sigue_igual": True, "mision_id": mi["id"]}
    )
    j = r.json()
    assert j["mision_cumplida"] is True and j["karma_sumado"] == 1
    resp = fila("select karma from mision_respuestas where usuario_id = $1::uuid", uid)
    assert resp["karma"] == 1


def test_sigue_igual_sin_precio_vigente_422(client):
    loc, _, h, eans = _escenario(client)  # el local no tiene precios
    cuerpo = cuerpo_carga(loc, eans[0], "1")
    del cuerpo["precio"]
    r = client.post("/v1/precios", headers=h, json={**cuerpo, "sigue_igual": True})
    assert r.status_code == 422
    assert r.json()["detail"]["codigo"] == "sin_precio_vigente"


def test_sigue_igual_dos_veces_seguidas_no_suma_dos_veces(client):
    loc, _, h, eans = _escenario(client, viejo_en_local=True)
    cuerpo = cuerpo_carga(loc, eans[0], "1")
    del cuerpo["precio"]
    primero = client.post("/v1/precios", headers=h, json={**cuerpo, "sigue_igual": True})
    segundo = client.post("/v1/precios", headers=h, json={**cuerpo, "sigue_igual": True})
    assert primero.json()["karma_sumado"] == 1
    # Ya quedó fresco: no hay nada más para renovar (y no suma de nuevo).
    assert segundo.status_code == 422
    assert segundo.json()["detail"]["codigo"] == "ya_esta_fresco"


def test_sigue_igual_exige_geofence(client):
    loc, _, h, eans = _escenario(client, viejo_en_local=True)
    cuerpo = cuerpo_carga(loc, eans[0], "1", lat=-10.0, lng=-50.0)
    del cuerpo["precio"]
    r = client.post("/v1/precios", headers=h, json={**cuerpo, "sigue_igual": True})
    assert r.status_code == 403 and r.json()["detail"]["codigo"] == "fuera_de_rango"


def test_precio_y_sigue_igual_a_la_vez_o_ninguno_422(client):
    loc, _, h, eans = _escenario(client)
    ambos = cuerpo_carga(loc, eans[0], "10")
    assert (
        client.post("/v1/precios", headers=h, json={**ambos, "sigue_igual": True}).status_code
        == 422
    )
    ninguno = cuerpo_carga(loc, eans[0], "10")
    del ninguno["precio"]
    assert client.post("/v1/precios", headers=h, json=ninguno).status_code == 422


def test_tope_diario_de_karma_de_misiones(client, config_temporal):
    config_temporal("mision_karma_max_dia", "6")
    loc, _, h, _ = _escenario(client, productos=2)
    a, b = _misiones(client, h)[:2]
    primera = _cargar(client, h, loc, a["ean"], mision_id=a["id"]).json()
    segunda = _cargar(client, h, loc, b["ean"], mision_id=b["id"]).json()
    assert primera["karma_sumado"] == 1 + 5
    assert segunda["karma_sumado"] == 1 + 1  # solo quedaba 1 del tope de 6
    assert segunda["mision_cumplida"] is True


def test_mision_ajena_no_da_bonus(client):
    loc, _, h, _ = _escenario(client)
    ajena = _misiones(client, h)[0]
    _, h2 = m.usuario(client)
    r = _cargar(client, h2, loc, ajena["ean"], mision_id=ajena["id"]).json()
    assert r["mision_cumplida"] is False and r["karma_sumado"] == 1
    assert fila("select count(*) n from mision_reservas where id = $1::uuid", ajena["id"])["n"] == 1


def test_sigue_igual_sobre_un_precio_fresco_422(client):
    loc, otro = m.local(), m.local(lat=-30.0, lng=-60.0)
    uid, h = m.usuario(client)
    e = m.producto(1)
    m.precio(e, otro, uid=uid)
    m.precio(e, loc, uid=uid, hace_dias=1)  # verde: no hay nada que renovar
    cuerpo = cuerpo_carga(loc, e, "1")
    del cuerpo["precio"]
    r = client.post("/v1/precios", headers=h, json={**cuerpo, "sigue_igual": True})
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "ya_esta_fresco"
