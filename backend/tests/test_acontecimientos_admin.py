"""ABM de acontecimientos en el panel (`/v1/admin/acontecimientos`, corte 23)."""

import uuid

import pytest

from tests.conftest import make_token
from tests.db import fila, hacer_admin, sql


@pytest.fixture(autouse=True)
def _limpiar():
    yield
    sql("delete from acontecimientos where texto like 'adm-%'")
    sql("delete from categorias where nombre like 'adm-%'")


@pytest.fixture
def admin(client):
    headers = {"Authorization": f"Bearer {make_token()}"}
    hacer_admin(client.get("/v1/me", headers=headers).json()["id"])
    return headers


def _categoria(client, admin, nombre="adm-Combustibles"):
    r = client.post("/v1/admin/categorias", headers=admin, json={"nombre": nombre})
    assert r.status_code == 201
    return r.json()["id"]


def _alta(client, admin, **extra):
    body = {"fecha": "2026-11-20", "texto": "adm-Aumento de combustibles 30%", **extra}
    r = client.post("/v1/admin/acontecimientos", headers=admin, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_alta_global_y_acotada(client, admin):
    g = _alta(client, admin)
    assert g["categorias"] == [] and g["activo"] is True and g["fecha"] == "2026-11-20"
    cid = _categoria(client, admin)
    a = _alta(client, admin, texto="adm-acotado", categoria_ids=[cid])
    assert [c["id"] for c in a["categorias"]] == [cid]
    lista = client.get("/v1/admin/acontecimientos", headers=admin).json()
    assert {g["id"], a["id"]} <= {x["id"] for x in lista}


def test_la_lista_va_de_mas_nuevo_a_mas_viejo(client, admin):
    _alta(client, admin, fecha="2026-01-01", texto="adm-viejo")
    _alta(client, admin, fecha="2026-06-01", texto="adm-nuevo")
    lista = [x for x in client.get("/v1/admin/acontecimientos", headers=admin).json()
             if x["texto"] in ("adm-viejo", "adm-nuevo")]  # fmt: skip
    assert [x["texto"] for x in lista] == ["adm-nuevo", "adm-viejo"]


def test_editar_reemplaza_categorias_y_vacio_lo_vuelve_global(client, admin):
    c1, c2 = _categoria(client, admin, "adm-Uno"), _categoria(client, admin, "adm-Dos")
    a = _alta(client, admin, categoria_ids=[c1])
    r = client.patch(
        f"/v1/admin/acontecimientos/{a['id']}",
        headers=admin,
        json={"categoria_ids": [c2], "texto": "adm-cambiado"},
    )
    assert r.status_code == 200
    assert [c["id"] for c in r.json()["categorias"]] == [c2] and r.json()["texto"] == "adm-cambiado"
    r = client.patch(
        f"/v1/admin/acontecimientos/{a['id']}", headers=admin, json={"categoria_ids": []}
    )
    assert r.json()["categorias"] == []


def test_patch_con_null_explicito_no_rompe_ni_cambia_nada(client, admin):
    c = _categoria(client, admin, "adm-Nulos")
    a = _alta(client, admin, categoria_ids=[c])
    r = client.patch(
        f"/v1/admin/acontecimientos/{a['id']}",
        headers=admin,
        json={"texto": None, "fecha": None, "activo": None, "categoria_ids": None},
    )
    assert r.status_code == 200, r.text
    assert r.json()["texto"] == a["texto"] and r.json()["fecha"] == a["fecha"]
    assert r.json()["activo"] is True and [x["id"] for x in r.json()["categorias"]] == [c]


def test_desactivar_y_borrar(client, admin):
    a = _alta(client, admin)
    r = client.patch(f"/v1/admin/acontecimientos/{a['id']}", headers=admin, json={"activo": False})
    assert r.json()["activo"] is False
    assert client.delete(f"/v1/admin/acontecimientos/{a['id']}", headers=admin).status_code == 204
    assert client.delete(f"/v1/admin/acontecimientos/{a['id']}", headers=admin).status_code == 404
    r = client.patch(f"/v1/admin/acontecimientos/{a['id']}", headers=admin, json={"activo": True})
    assert r.status_code == 404


def test_categoria_inexistente_da_422(client, admin):
    r = client.post(
        "/v1/admin/acontecimientos",
        headers=admin,
        json={"fecha": "2026-11-20", "texto": "adm-x", "categoria_ids": [str(uuid.uuid4())]},
    )
    assert r.status_code == 422 and "categoría inexistente" in r.json()["detail"]


@pytest.mark.parametrize("texto", ["", "   ", "x" * 121])
def test_texto_invalido_da_422(client, admin, texto):
    r = client.post(
        "/v1/admin/acontecimientos", headers=admin, json={"fecha": "2026-11-20", "texto": texto}
    )
    assert r.status_code == 422


def test_usuario_comun_403(client):
    h = {"Authorization": f"Bearer {make_token()}"}
    assert client.get("/v1/admin/acontecimientos", headers=h).status_code == 403
    r = client.post(
        "/v1/admin/acontecimientos", headers=h, json={"fecha": "2026-11-20", "texto": "x"}
    )
    assert r.status_code == 403


def test_auditoria_en_alta_edicion_y_baja(client, admin):
    a = _alta(client, admin)
    client.patch(f"/v1/admin/acontecimientos/{a['id']}", headers=admin, json={"activo": False})
    client.delete(f"/v1/admin/acontecimientos/{a['id']}", headers=admin)
    for accion in ("acontecimiento.crear", "acontecimiento.editar", "acontecimiento.borrar"):
        assert fila(
            "select 1 as x from auditoria_admin where accion = $1 and entidad_id = $2",
            accion,
            a["id"],
        ), accion
    assert (
        fila("select count(*) as n from auditoria_admin where entidad_id = $1", a["id"])["n"] == 3
    )
