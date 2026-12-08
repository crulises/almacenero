"""GET /v1/misiones y responder (parte B)."""

import pytest

from tests import misiones_utiles as m

LAT, LNG = -34.6, -58.4


@pytest.fixture(autouse=True)
def _limpio():
    m.limpiar()
    yield
    m.limpiar()


def _pedir(client, h, lat=LAT, lng=LNG, precision=10):
    return client.get(
        "/v1/misiones", headers=h, params={"lat": lat, "lng": lng, "precision_m": precision}
    )


def _escenario(client, productos=4):
    loc, otro = m.local(), m.local(lat=-30.0, lng=-60.0)
    uid, h = m.usuario(client)
    otros = [m.usuario(client)[0] for _ in range(3)]
    for n in range(1, productos + 1):
        e = m.producto(n)
        m.precio(e, otro, uid=uid)
        for u in otros:
            m.escanear(u, e)
    return loc, uid, h


def test_ok_devuelve_hasta_3_con_motivo(client):
    loc, _, h = _escenario(client)
    r = _pedir(client, h)
    assert r.status_code == 200
    j = r.json()
    assert j["estado"] == "ok" and j["local"]["id"] == loc
    assert j["cantidad"] == 3 == len(j["misiones"])
    mi = j["misiones"][0]
    assert mi["tipo"] == "sin_precio" and mi["karma"] == 5
    assert mi["motivo"] == "Nadie lo cargó acá todavía"
    assert {"id", "ean", "nombre", "vence_en"} <= set(mi)


def test_motivo_de_precio_viejo(client):
    loc, otro = m.local(), m.local(lat=-30.0, lng=-60.0)
    uid, h = m.usuario(client)
    e = m.producto(1)
    m.precio(e, otro, uid=uid)
    m.precio(e, loc, uid=uid, hace_dias=30)
    for _ in range(3):
        m.escanear(m.usuario(client)[0], e)
    mi = _pedir(client, h).json()["misiones"][0]
    assert mi["tipo"] == "refrescar" and mi["motivo"] == "Precio de hace 30 días"
    assert mi["precio_actual"] == "100.00" and mi["edad_dias"] == 30 and mi["karma"] == 3


def test_fuera_de_un_local_lo_explica(client):
    m.local()
    _, h = m.usuario(client)
    j = _pedir(client, h, lat=-10.0, lng=-50.0).json()
    assert j["estado"] == "fuera_de_local" and j["local"] is None and j["misiones"] == []
    assert j["mensaje"]


def test_local_no_habilitado_lo_explica(client):
    m.local(habilitado=False)
    _, h = m.usuario(client)
    j = _pedir(client, h).json()
    assert j["estado"] == "local_no_habilitado" and j["misiones"] == [] and j["local"]["id"]


def test_gps_impreciso_lo_explica(client):
    m.local()
    _, h = m.usuario(client)
    j = _pedir(client, h, precision=500).json()
    assert j["estado"] == "sin_ubicacion_precisa" and j["misiones"] == []


def test_responder_rechazada_204_y_ya_no_vuelve(client):
    _, _, h = _escenario(client, productos=3)
    primera = _pedir(client, h).json()["misiones"][0]
    r = client.post(
        f"/v1/misiones/{primera['id']}/responder", headers=h, json={"respuesta": "rechazada"}
    )
    assert r.status_code == 204
    otra = _pedir(client, h).json()["misiones"]
    assert primera["ean"] not in {x["ean"] for x in otra}


def test_otra_persona_no_puede_responder_la_mia(client):
    _, _, h = _escenario(client)
    mia = _pedir(client, h).json()["misiones"][0]
    _, h2 = m.usuario(client)
    r = client.post(
        f"/v1/misiones/{mia['id']}/responder", headers=h2, json={"respuesta": "no_encontrado"}
    )
    assert r.status_code == 404


def test_respuesta_invalida_422(client):
    _, _, h = _escenario(client)
    mia = _pedir(client, h).json()["misiones"][0]
    r = client.post(
        f"/v1/misiones/{mia['id']}/responder", headers=h, json={"respuesta": "cumplida"}
    )
    assert r.status_code == 422


def test_restringida_403(client):
    m.local()
    _, h = m.usuario(client, karma=-20)
    assert _pedir(client, h).status_code == 403


def test_toma_el_local_habilitado_mas_cercano_aunque_haya_uno_no_habilitado_mas_cerca(client):
    # Calle comercial: una despensa verificada sin misiones a ~40 m y un súper habilitado a ~110 m.
    m.local(habilitado=False, lat=LAT + 0.00036, lng=LNG)
    super_ = m.local(lat=LAT - 0.00099, lng=LNG)
    _, h = m.usuario(client)
    j = _pedir(client, h).json()
    assert j["estado"] == "ok" and j["local"]["id"] == super_
