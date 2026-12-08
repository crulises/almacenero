"""Candidatas y puntaje de las misiones (parte B): demanda × necesidad × rubro."""

import pytest

from app.services import misiones
from tests import misiones_utiles as m
from tests.db import sql


@pytest.fixture(autouse=True)
def _limpio():
    m.limpiar()
    yield
    m.limpiar()


def _candidatas(local_id, uid):
    return m.conectar_y_correr(lambda c: misiones.candidatas(c, local_id, uid))


def _escaneado_por(client, ean, personas, **kw):
    """`personas` usuarios distintos escanean el producto; devuelve el primero."""
    uids = [m.usuario(client, **kw)[0] for _ in range(personas)]
    for u in uids:
        m.escanear(u, ean)
    return uids[0]


def test_la_misma_persona_cuenta_una_vez(client, config_temporal):
    config_temporal("mision_min_personas", "2")
    uid, _ = m.usuario(client)
    loc = m.local()
    e = m.producto(1)
    m.precio(e, m.local(), uid=uid)  # tiene precio en otro local
    m.escanear(uid, e, veces=10)
    assert _candidatas(loc, uid) == []


def test_sin_precio_pesa_mas_que_rojo_y_amarillo(client):
    loc, otro = m.local(), m.local()
    uid, _ = m.usuario(client)
    for n in (1, 2, 3):
        e = m.producto(n)
        m.precio(e, otro, uid=uid)  # existe en otro local
        _escaneado_por(client, e, 3)
    m.precio(m.ean(2), loc, uid=uid, hace_dias=30)  # rojo
    m.precio(m.ean(3), loc, uid=uid, hace_dias=10)  # amarillo (> 7 y <= 21)
    res = _candidatas(loc, uid)
    assert [(c.ean, c.tipo) for c in res] == [
        (m.ean(1), "sin_precio"),
        (m.ean(2), "refrescar"),
        (m.ean(3), "refrescar"),
    ]
    assert [c.puntaje for c in res] == [9, 6, 3]
    assert res[0].karma == 5 and res[1].karma == 3
    assert res[1].edad_dias == 30 and res[0].precio_actual is None


def test_verde_no_es_candidato(client):
    loc, otro = m.local(), m.local()
    uid, _ = m.usuario(client)
    e = m.producto(1)
    m.precio(e, otro, uid=uid)
    m.precio(e, loc, uid=uid, hace_dias=2)
    _escaneado_por(client, e, 3)
    assert _candidatas(loc, uid) == []


def test_escaneo_no_encontrado_no_cuenta(client):
    loc, otro = m.local(), m.local()
    uid, _ = m.usuario(client)
    e = m.producto(1)
    m.precio(e, otro, uid=uid)
    for _ in range(3):
        u, _ = m.usuario(client)
        m.escanear(u, e, encontrado=False)
    assert _candidatas(loc, uid) == []


def test_cuenta_nueva_no_infla_la_demanda(client):
    loc, otro = m.local(), m.local()
    uid, _ = m.usuario(client)
    e = m.producto(1)
    m.precio(e, otro, uid=uid)
    _escaneado_por(client, e, 3, antiguo=False)
    assert _candidatas(loc, uid) == []


def test_producto_sin_precio_en_ningun_local_no_es_candidato(client):
    loc = m.local()
    uid, _ = m.usuario(client)
    e = m.producto(1)
    _escaneado_por(client, e, 3)
    assert _candidatas(loc, uid) == []


def test_escaneo_fuera_de_ventana_no_cuenta(client):
    loc, otro = m.local(), m.local()
    uid, _ = m.usuario(client)
    e = m.producto(1)
    m.precio(e, otro, uid=uid)
    for _ in range(3):
        u, _ = m.usuario(client)
        m.escanear(u, e, dias=40)
    assert _candidatas(loc, uid) == []


def test_rubro_prioritario_sube_el_puntaje(client):
    loc, otro = m.local(), m.local()
    uid, _ = m.usuario(client)
    e1, e2 = m.producto(1), m.producto(2)
    for e in (e1, e2):
        m.precio(e, otro, uid=uid)
        _escaneado_por(client, e, 3)
    sql("insert into categorias (nombre, prioridad_mision) values ('mis-cat', 2)")
    sql(
        "insert into productos_categorias (producto_id, categoria_id) "
        "select p.id, c.id from productos_canonicos p, categorias c "
        "where p.ean = $1 and c.nombre = 'mis-cat'",
        e2,
    )
    try:
        res = _candidatas(loc, uid)
    finally:
        sql("delete from categorias where nombre = 'mis-cat'")
    assert [(c.ean, c.puntaje) for c in res] == [(e2, 18), (e1, 9)]


def test_desempata_el_mas_viejo(client):
    loc, otro = m.local(), m.local()
    uid, _ = m.usuario(client)
    for n, dias in ((1, 25), (2, 40)):
        e = m.producto(n)
        m.precio(e, otro, uid=uid)
        m.precio(e, loc, uid=uid, hace_dias=dias)
        _escaneado_por(client, e, 3)
    assert [c.ean for c in _candidatas(loc, uid)] == [m.ean(2), m.ean(1)]
