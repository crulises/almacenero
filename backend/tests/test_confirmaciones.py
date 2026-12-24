"""Confirmaciones de precios (parte C, primer corte): la cuenta, confirmar, corregir y karma."""

import pytest

from tests import misiones_utiles as m
from tests.db import cuerpo_carga, fila, poner_estado, sql

LAT, LNG = -34.6, -58.4
AQUI = {"lat": LAT, "lng": LNG, "precision_m": 5}


@pytest.fixture(autouse=True)
def _limpio():
    m.limpiar()  # borrar precios se lleva sus votos (cascada)
    yield
    m.limpiar()


def _escenario(client, *, hace_dias=0):
    """Un local con un precio de 100 cargado por `autor`; devuelve (local, ean, autor, h_autor)."""
    loc, e = m.local(), m.producto(1)
    autor, h = m.usuario(client)
    m.precio(e, loc, "100", uid=autor, hace_dias=hace_dias)
    return loc, e, autor, h


def _fila(client, h, ean):
    r = client.get(f"/v1/productos/{ean}/precios/vigentes", headers=h)
    assert r.status_code == 200
    return r.json()[0]


def _confirmar(client, h, precio_id, **donde):
    return client.post(f"/v1/precios/{precio_id}/confirmar", headers=h, json={**AQUI, **donde})


def _karma(uid):
    return fila("select karma from usuarios where id = $1::uuid", uid)["karma"]


def _mismo_dispositivo(a, b):
    for uid in (a, b):
        sql(
            "insert into dispositivos (hash, auth_id) "
            "select $2, auth_id from usuarios where id = $1::uuid",
            uid,
            "a" * 64,
        )


# -------------------------------------------------------------------- la cuenta


def test_sin_confirmaciones_es_cero_y_marca_lo_propio(client):
    _, e, _, h_autor = _escenario(client)
    _, h = m.usuario(client)
    mio, ajeno = _fila(client, h_autor, e), _fila(client, h, e)
    assert (mio["confirmaciones"], mio["es_mio"]) == (0, True)
    assert (ajeno["confirmaciones"], ajeno["es_mio"], ajeno["ya_voto"]) == (0, False, False)
    assert ajeno["precio_id"]


def test_cargar_el_mismo_valor_confirma_y_cambiarlo_reinicia(client):
    loc, e, _, h = _escenario(client, hace_dias=2)
    otro, _ = m.usuario(client)
    m.precio(e, loc, "100", uid=otro, hace_dias=1)
    assert _fila(client, h, e)["confirmaciones"] == 1
    m.precio(e, loc, "120", uid=otro)
    assert _fila(client, h, e)["confirmaciones"] == 0


def test_no_cuentan_el_mismo_dispositivo_ni_las_restringidas(client):
    loc, e, autor, h = _escenario(client, hace_dias=2)
    gemelo, _ = m.usuario(client)
    _mismo_dispositivo(autor, gemelo)
    restringida, _ = m.usuario(client, karma=-20)
    m.precio(e, loc, "100", uid=gemelo, hace_dias=1)
    m.precio(e, loc, "100", uid=restringida)
    assert _fila(client, h, e)["confirmaciones"] == 0


# -------------------------------------------------------------------- confirmar


def test_confirmar_fresco_suma_una_vez_a_cada_uno(client):
    _, e, autor, _ = _escenario(client)
    uid, h = m.usuario(client)
    precio_id = _fila(client, h, e)["precio_id"]
    r = _confirmar(client, h, precio_id)
    assert r.status_code == 200
    assert r.json() == {"karma": 1, "karma_sumado": 1, "confirmaciones": 1, "renovado": False}
    assert _karma(autor) == 1
    assert fila("select resultado from validaciones where user_id = $1::uuid", uid)[0] == "ok"
    repetido = _confirmar(client, h, precio_id).json()
    assert (repetido["karma_sumado"], _karma(autor)) == (0, 1)
    assert _fila(client, h, e)["ya_voto"] is True
    # La segunda persona suma la suya, pero quien cargó ya cobró.
    _, h2 = m.usuario(client)
    assert _confirmar(client, h2, precio_id).json()["confirmaciones"] == 2
    assert _karma(autor) == 1


def test_confirmar_un_precio_viejo_lo_renueva_y_paga_sigue_igual(client):
    _, e, _, _ = _escenario(client, hace_dias=30)
    _, h = m.usuario(client)
    j = _confirmar(client, h, _fila(client, h, e)["precio_id"]).json()
    assert (j["renovado"], j["karma_sumado"], j["confirmaciones"]) == (True, 1, 1)
    despues = _fila(client, h, e)
    assert (despues["edad_dias"], despues["precio"], despues["es_mio"]) == (0, "100.00", True)


def test_rechazos_propio_lejos_y_precio_que_cambio(client):
    loc, e, autor, h_autor = _escenario(client, hace_dias=1)
    _, h = m.usuario(client)
    precio_id = _fila(client, h, e)["precio_id"]
    propio = _confirmar(client, h_autor, precio_id)
    assert (propio.status_code, propio.json()["detail"]["codigo"]) == (422, "precio_propio")
    lejos = _confirmar(client, h, precio_id, lat=-30.0, lng=-60.0)
    assert (lejos.status_code, lejos.json()["detail"]["codigo"]) == (403, "fuera_de_rango")
    m.precio(e, loc, "120", uid=autor)
    viejo = _confirmar(client, h, precio_id)
    assert (viejo.status_code, viejo.json()["detail"]["codigo"]) == (409, "precio_cambio")
    inexistente = _confirmar(client, h, "00000000-0000-0000-0000-000000000000")
    assert inexistente.status_code == 404


def test_una_cuenta_del_mismo_dispositivo_vota_pero_no_paga_ni_cuenta(client):
    _, e, autor, _ = _escenario(client)
    gemelo, h = m.usuario(client)
    _mismo_dispositivo(autor, gemelo)
    j = _confirmar(client, h, _fila(client, h, e)["precio_id"]).json()
    assert (j["karma_sumado"], j["confirmaciones"], _karma(autor)) == (0, 0, 0)


def test_tope_diario_de_karma_por_confirmar(client, config_temporal):
    config_temporal("validacion_karma_max_dia", "1")
    loc, e, autor, _ = _escenario(client)
    e2 = m.producto(2)
    m.precio(e2, loc, "50", uid=autor)
    _, h = m.usuario(client)
    assert _confirmar(client, h, _fila(client, h, e)["precio_id"]).json()["karma_sumado"] == 1
    assert _confirmar(client, h, _fila(client, h, e2)["precio_id"]).json()["karma_sumado"] == 0


# -------------------------------------------------------------------- «No» y sigue igual


def _cargar(client, h, loc, ean, precio, **extra):
    return client.post("/v1/precios", headers=h, json=cuerpo_carga(loc, ean, precio, **extra))


def test_corregir_con_otro_valor_anota_mal_y_con_el_mismo_ok(client):
    loc, e, autor, _ = _escenario(client, hace_dias=1)
    uid, h = m.usuario(client)
    anterior = _fila(client, h, e)["precio_id"]
    assert _cargar(client, h, loc, e, "100", corrige_precio_id=anterior).status_code == 201
    assert fila("select resultado from validaciones where user_id = $1::uuid", uid)[0] == "ok"
    assert _karma(autor) == 1

    otro, h2 = m.usuario(client)
    vigente = _fila(client, h2, e)["precio_id"]
    assert _cargar(client, h2, loc, e, "130", corrige_precio_id=vigente).status_code == 201
    assert fila("select resultado from validaciones where user_id = $1::uuid", otro)[0] == "mal"
    assert _fila(client, h2, e)["precio"] == "130.00"
    assert _karma(autor) == 1  # nadie pierde karma por un «No»


def test_corregir_un_precio_que_ya_no_es_el_vigente_no_carga(client):
    loc, e, autor, _ = _escenario(client, hace_dias=1)
    _, h = m.usuario(client)
    anterior = _fila(client, h, e)["precio_id"]
    m.precio(e, loc, "120", uid=autor)
    r = _cargar(client, h, loc, e, "130", corrige_precio_id=anterior)
    assert (r.status_code, r.json()["detail"]["codigo"]) == (409, "precio_cambio")
    assert _fila(client, h, e)["precio"] == "120.00"


def test_sigue_igual_sobre_un_precio_ajeno_anota_ok(client):
    loc, e, autor, _ = _escenario(client, hace_dias=30)
    uid, h = m.usuario(client)
    r = client.post("/v1/precios", headers=h, json=cuerpo_carga(loc, e, None, sigue_igual=True))
    assert r.status_code == 201
    assert fila("select resultado from validaciones where user_id = $1::uuid", uid)[0] == "ok"
    assert (_karma(autor), _fila(client, h, e)["confirmaciones"]) == (1, 1)


def test_el_bono_a_quien_cargo_tambien_respeta_el_tope_de_quien_vota(client, config_temporal):
    """Alternar valores y confirmarse de a dos no puede sumar sin límite."""
    config_temporal("validacion_karma_max_dia", "1")
    loc, e, autor, _ = _escenario(client)
    _, h = m.usuario(client)
    for valor in ("100", "120", "130"):
        if valor != "100":
            m.precio(e, loc, valor, uid=autor)
        _confirmar(client, h, _fila(client, h, e)["precio_id"])
    assert _karma(autor) == 1


def test_quien_cargo_en_medio_de_la_racha_no_se_confirma(client):
    loc, e, _, _ = _escenario(client, hace_dias=2)
    medio, h = m.usuario(client)
    ultimo, _ = m.usuario(client)
    m.precio(e, loc, "100", uid=medio, hace_dias=1)
    m.precio(e, loc, "100", uid=ultimo)
    fila_medio = _fila(client, h, e)
    assert fila_medio["es_mio"] is True
    r = _confirmar(client, h, fila_medio["precio_id"])
    assert r.json()["detail"]["codigo"] == "precio_propio"


def test_no_cuentan_las_cuentas_dadas_de_baja(client):
    loc, e, _, h = _escenario(client, hace_dias=2)
    baja, _ = m.usuario(client)
    m.precio(e, loc, "100", uid=baja, hace_dias=1)
    poner_estado(baja, "baja")
    assert _fila(client, h, e)["confirmaciones"] == 0
