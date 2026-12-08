"""Esquema, tunables y eventos de las misiones (parte B, corte 28)."""

import asyncpg
import pytest

from tests.conftest import make_token
from tests.db import fila, hacer_admin, sql

CLAVES = [
    "mision_ventana_demanda_dias", "mision_min_personas", "mision_demanda_karma_min",
    "mision_demanda_cuenta_dias", "mision_peso_sin_precio", "mision_peso_rojo",
    "mision_peso_amarillo", "mision_max_por_visita", "mision_reserva_horas",
    "mision_rechazo_dias", "mision_ausencia_min_reportes", "mision_ausencia_dias",
    "karma_mision_sin_precio", "karma_mision_refrescar", "karma_sigue_igual",
    "mision_karma_max_dia",
]  # fmt: skip


def test_esquema_de_misiones():
    cols = fila(
        "select count(*) n from information_schema.columns where "
        "(table_name='locales' and column_name='misiones_habilitadas') or "
        "(table_name='categorias' and column_name='prioridad_mision') or "
        "(table_name='mision_respuestas' and column_name='karma')"
    )
    assert cols["n"] == 3
    assert fila("select to_regclass('mision_reservas') r")["r"] is not None


def test_checks_de_tipo_y_respuesta(client):
    h = {"Authorization": f"Bearer {make_token()}"}
    uid = client.get("/v1/me", headers=h).json()["id"]
    sql(
        "insert into productos_canonicos (ean, nombre, origen) "
        "values ('7790000000901', 'Mis esquema', 'manual') on conflict do nothing"
    )
    sql(
        "insert into locales (nombre, ubicacion) "
        "values ('mis-esquema', st_makepoint(-58, -34)::geography)"
    )
    insertar = (
        "insert into mision_respuestas "
        "(usuario_id, local_id, producto_canonico_id, tipo, respuesta)"
        " select $1::uuid, l.id, p.id, $2, $3 from locales l, productos_canonicos p"
        " where l.nombre = 'mis-esquema' and p.ean = '7790000000901'"
    )
    try:
        sql(insertar, uid, "refrescar", "cumplida")  # válido
        with pytest.raises(asyncpg.CheckViolationError):
            sql(insertar, uid, "x", "cumplida")
        with pytest.raises(asyncpg.CheckViolationError):
            sql(insertar, uid, "refrescar", "x")
    finally:
        sql("delete from locales where nombre = 'mis-esquema'")


def test_eventos_de_mision(client):
    h = {"Authorization": f"Bearer {make_token()}"}
    ok = client.post(
        "/v1/eventos",
        headers=h,
        json={
            "eventos": [
                {
                    "tipo": "mision.mostrada",
                    "datos": {"local_id": "00000000-0000-0000-0000-000000000001", "cantidad": 2},
                }
            ]
        },
    )
    assert ok.status_code == 201
    mal = client.post(
        "/v1/eventos",
        headers=h,
        json={"eventos": [{"tipo": "mision.abierta", "datos": {"extra": 1}}]},
    )
    assert mal.status_code == 422


def test_los_tunables_estan_en_el_panel(client):
    h = {"Authorization": f"Bearer {make_token()}"}
    uid = client.get("/v1/me", headers=h).json()["id"]
    hacer_admin(uid)
    claves = {i["clave"] for i in client.get("/v1/admin/config", headers=h).json()}
    assert set(CLAVES) <= claves
