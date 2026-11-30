"""Interruptores del gráfico del historial (corte 24): apagados, se prenden desde el panel."""

from tests.conftest import make_token
from tests.db import hacer_rol

CLAVES = ("grafico_zoom_activo", "grafico_promedios_activo")


def _admin(client):
    h = {"Authorization": f"Bearer {make_token()}"}
    hacer_rol(client.get("/v1/me", headers=h).json()["id"], "admin")
    return h


def _valor(client, h, clave):
    items = client.get("/v1/config", headers=h).json()
    return next((i["valor"] for i in items if i["clave"] == clave and i["rubro"] is None), None)


def test_aparecen_en_el_panel_apagados_por_defecto(client):
    h = _admin(client)
    items = {i["clave"]: i for i in client.get("/v1/admin/config", headers=h).json()}
    for clave in CLAVES:
        assert items[clave]["valor"] is False
        assert items[clave]["default"] is False


def test_el_admin_los_prende_y_la_app_los_ve(client, config_temporal):
    h = _admin(client)
    for clave in CLAVES:
        config_temporal(clave, "false")  # restaura al final
        r = client.put(f"/v1/admin/config/{clave}", headers=h, json={"valor": True})
        assert r.status_code == 200
        assert _valor(client, h, clave) is True


def test_tienen_que_ser_booleanos(client, config_temporal):
    h = _admin(client)
    config_temporal("grafico_zoom_activo", "false")
    r = client.put("/v1/admin/config/grafico_zoom_activo", headers=h, json={"valor": 1})
    assert r.status_code == 422
