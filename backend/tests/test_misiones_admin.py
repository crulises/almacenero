"""Panel de admin para las misiones: locales habilitados, rubros prioritarios, tablero."""

import pytest

from tests import misiones_utiles as m
from tests.conftest import make_token
from tests.db import fila, hacer_admin, sql


@pytest.fixture(autouse=True)
def _limpio():
    m.limpiar()
    yield
    m.limpiar()
    sql("delete from categorias where nombre like 'mis-%'")


def _admin(client):
    h = {"Authorization": f"Bearer {make_token()}"}
    hacer_admin(client.get("/v1/me", headers=h).json()["id"])
    return h


def test_el_admin_habilita_y_deshabilita_un_local_y_queda_auditado(client):
    adm = _admin(client)
    loc = m.local(habilitado=False)
    r = client.patch(f"/v1/admin/locales/{loc}", headers=adm, json={"misiones_habilitadas": True})
    assert r.status_code == 200 and r.json()["misiones_habilitadas"] is True
    assert fila("select misiones_habilitadas from locales where id = $1::uuid", loc)[0] is True
    aud = fila(
        "select antes::text a, despues::text d from auditoria_admin "
        "where entidad_id = $1 order by created_at desc limit 1",
        loc,
    )
    assert "misiones_habilitadas" in aud["d"]
    r = client.patch(f"/v1/admin/locales/{loc}", headers=adm, json={"misiones_habilitadas": False})
    assert r.json()["misiones_habilitadas"] is False


def test_se_filtran_los_locales_con_misiones(client):
    adm = _admin(client)
    con, sin = m.local(), m.local(habilitado=False)
    r = client.get("/v1/admin/locales", headers=adm, params={"misiones_habilitadas": True})
    ids = {x["id"] for x in r.json()["items"]}
    assert con in ids and sin not in ids


def test_un_usuario_comun_no_puede_habilitar(client):
    h = {"Authorization": f"Bearer {make_token()}"}
    client.get("/v1/me", headers=h)
    loc = m.local(habilitado=False)
    r = client.patch(f"/v1/admin/locales/{loc}", headers=h, json={"misiones_habilitadas": True})
    assert r.status_code == 403


def test_prioridad_de_rubro(client):
    adm = _admin(client)
    cat = client.post("/v1/admin/categorias", headers=adm, json={"nombre": "mis-lacteos"}).json()
    assert cat["prioridad_mision"] == 1
    r = client.patch(
        f"/v1/admin/categorias/{cat['id']}", headers=adm, json={"prioridad_mision": 2.5}
    )
    assert r.status_code == 200 and r.json()["prioridad_mision"] == 2.5
    assert r.json()["nombre"] == "mis-lacteos"
    for mala in (0, -1):
        r = client.patch(
            f"/v1/admin/categorias/{cat['id']}", headers=adm, json={"prioridad_mision": mala}
        )
        assert r.status_code == 422


def test_resumen_cuenta_bien(client):
    adm = _admin(client)
    uid, h = m.usuario(client)
    loc = m.local()
    e = m.producto(1)
    sql(
        "insert into mision_respuestas "
        "(usuario_id, local_id, producto_canonico_id, tipo, respuesta, karma) "
        "select $1::uuid, $2::uuid, p.id, 'sin_precio', r, 0 "
        "from productos_canonicos p, unnest(array['cumplida','cumplida','rechazada',"
        "'no_encontrado']) r where p.ean = $3",
        uid,
        loc,
        e,
    )
    client.post(
        "/v1/eventos",
        headers=h,
        json={"eventos": [{"tipo": "mision.mostrada", "datos": {"local_id": loc, "cantidad": 3}}]},
    )
    j = client.get("/v1/admin/misiones/resumen", headers=adm, params={"dias": 30}).json()
    assert (j["cumplidas"], j["rechazadas"], j["no_encontrado"]) == (2, 1, 1)
    assert j["mostradas"] >= 1
    mio = next(x for x in j["por_local"] if x["local_id"] == loc)
    assert (mio["cumplidas"], mio["rechazadas"]) == (2, 1)


def test_resumen_es_solo_para_admin(client):
    h = {"Authorization": f"Bearer {make_token()}"}
    client.get("/v1/me", headers=h)
    assert client.get("/v1/admin/misiones/resumen", headers=h).status_code == 403


@pytest.mark.parametrize(
    "clave", ["mision_min_personas", "mision_max_por_visita", "mision_reserva_horas"]
)
def test_los_tunables_clave_no_pueden_ser_cero(client, clave):
    adm = _admin(client)
    r = client.put(f"/v1/admin/config/{clave}", headers=adm, json={"valor": 0})
    assert r.status_code == 422


def test_habilitar_con_null_es_422_no_500(client):
    adm = _admin(client)
    loc = m.local(habilitado=False)
    r = client.patch(f"/v1/admin/locales/{loc}", headers=adm, json={"misiones_habilitadas": None})
    assert r.status_code == 422
