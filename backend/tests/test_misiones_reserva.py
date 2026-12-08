"""Reserva por persona, rechazos y «no lo encuentro» (parte B)."""

import asyncio
from uuid import UUID

import asyncpg
import pytest

from app.config import get_settings
from app.services import misiones
from tests import misiones_utiles as m
from tests.db import sql


@pytest.fixture(autouse=True)
def _limpio():
    m.limpiar()
    yield
    m.limpiar()


def _escenario(client, productos=5):
    """Un local con `productos` candidatas «sin precio» y tres usuarios con ganas."""
    loc, otro = m.local(), m.local()
    uids = [m.usuario(client)[0] for _ in range(3)]
    eans = []
    for n in range(1, productos + 1):
        e = m.producto(n)
        m.precio(e, otro, uid=uids[0])
        for u in uids:
            m.escanear(u, e)
        eans.append(e)
    return loc, uids, eans


def _obtener(uid, loc):
    return m.conectar_y_correr(lambda c: misiones.obtener(c, UUID(uid), UUID(loc)))


def _eans(ms):
    return {x.candidata.ean for x in ms}


def test_la_misma_persona_recibe_las_mismas(client):
    loc, (a, *_), _ = _escenario(client)
    primera = _obtener(a, loc)
    segunda = _obtener(a, loc)
    assert len(primera) == 3
    assert [x.id for x in primera] == [x.id for x in segunda]


def test_dos_personas_reciben_misiones_distintas(client):
    loc, (a, b, _), _ = _escenario(client)

    async def pedir(uid):
        conn = await asyncpg.connect(get_settings().database_url)
        try:
            return await misiones.obtener(conn, UUID(uid), UUID(loc))
        finally:
            await conn.close()

    async def ambas():
        return await asyncio.gather(pedir(a), pedir(b))

    para_a, para_b = asyncio.run(ambas())
    assert _eans(para_a).isdisjoint(_eans(para_b))
    assert len(para_a) + len(para_b) == 5  # 3 + las 2 que quedaban


def test_la_reserva_vencida_se_libera(client):
    loc, (a, b, _), _ = _escenario(client, productos=3)
    de_a = _obtener(a, loc)
    assert _obtener(b, loc) == []  # todo reservado por a
    sql("update mision_reservas set vence_en = now() - interval '1 minute'")
    assert _eans(_obtener(b, loc)) == _eans(de_a)


def test_rechazada_no_vuelve_en_la_ventana(client):
    loc, (a, *_), _ = _escenario(client, productos=3)
    primera = _obtener(a, loc)[0]
    m.conectar_y_correr(lambda c: misiones.responder(c, UUID(a), primera.id, "rechazada"))
    assert primera.candidata.ean not in _eans(_obtener(a, loc))
    # Pasada la ventana (7 días) vuelve a ofrecerse.
    sql("update mision_respuestas set created_at = now() - interval '10 days'")
    sql("delete from mision_reservas")
    assert primera.candidata.ean in _eans(_obtener(a, loc))


def test_no_encontrado_se_esconde_recien_con_dos_personas(client):
    loc, (a, b, c), _ = _escenario(client, productos=1)
    reportar = lambda uid: m.conectar_y_correr(  # noqa: E731
        lambda conn: _reportar(conn, uid, loc)
    )

    async def _reportar(conn, uid, local_id):
        mi = (await misiones.obtener(conn, UUID(uid), UUID(local_id)))[0]
        await misiones.responder(conn, UUID(uid), mi.id, "no_encontrado")

    reportar(a)
    assert len(_obtener(c, loc)) == 1  # una sola persona: señal débil
    sql("delete from mision_reservas")
    reportar(b)
    sql("delete from mision_reservas")
    assert _obtener(c, loc) == []  # dos personas distintas: se esconde


def test_si_otro_refresco_la_mision_se_cae(client):
    loc, otro = m.local(), m.local()
    uids = [m.usuario(client)[0] for _ in range(3)]
    e = m.producto(1)
    m.precio(e, otro, uid=uids[0])
    m.precio(e, loc, uid=uids[0], hace_dias=30)  # rojo en loc
    for u in uids:
        m.escanear(u, e)
    assert len(_obtener(uids[0], loc)) == 1
    m.precio(e, loc, uid=uids[1])  # alguien lo refrescó
    assert _obtener(uids[0], loc) == []


def test_responder_una_mision_ajena_falla(client):
    loc, (a, b, _), _ = _escenario(client)
    de_a = _obtener(a, loc)[0]
    with pytest.raises(misiones.MisionNoEncontrada):
        m.conectar_y_correr(lambda c: misiones.responder(c, UUID(b), de_a.id, "rechazada"))
