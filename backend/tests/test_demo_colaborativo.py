"""La demo colaborativa (`make demo-colaborativo`) deja lo que promete para un solo celular."""

import subprocess
from pathlib import Path

import pytest

from app.config import get_settings
from tests import misiones_utiles as m
from tests.db import fila

RAIZ = Path(__file__).resolve().parents[2]
LAT, LNG = -34.6, -58.4


def _psql(archivo: str, *variables: str) -> None:
    subprocess.run(
        ["psql", get_settings().database_url, "-v", "ON_ERROR_STOP=1", *variables,
         "-f", f"supabase/{archivo}"],
        cwd=RAIZ, check=True, capture_output=True,
    )  # fmt: skip


@pytest.fixture
def demo():
    m.limpiar()
    for n in range(1, 8):
        m.producto(n)
    _psql("demo_colaborativo.sql", "-v", f"lat={LAT}", "-v", f"lng={LNG}")
    yield
    _psql("demo_colaborativo_borrar.sql")
    m.limpiar()


def test_con_un_solo_usuario_hay_misiones_y_precios_por_confirmar(client, demo):
    _, h = m.usuario(client)
    r = client.get("/v1/misiones", headers=h, params={"lat": LAT, "lng": LNG, "precision_m": 5})
    j = r.json()
    assert j["estado"] == "ok" and {x["tipo"] for x in j["misiones"]} >= {"sin_precio", "refrescar"}

    vigentes = {}
    for n in range(1, 8):
        for f in client.get(f"/v1/productos/{m.ean(n)}/precios/vigentes", headers=h).json():
            if f["local_nombre"] == "demo-col-Súper del Barrio":
                vigentes[n] = f
    assert vigentes[6]["confirmaciones"] == 1 and vigentes[5]["confirmaciones"] == 0
    assert all(not f["es_mio"] and not f["ya_voto"] for f in vigentes.values())


def test_se_puede_volver_a_correr_y_se_borra_sin_dejar_nada(client, demo):
    _psql("demo_colaborativo.sql", "-v", f"lat={LAT}", "-v", f"lng={LNG}")
    _psql("demo_colaborativo_borrar.sql")
    assert fila("select count(*) n from locales where nombre like 'demo-col-%'")["n"] == 0
    assert fila("select count(*) n from usuarios where alias like 'demo-col-%'")["n"] == 0
    assert fila("select count(*) n from eventos where datos->>'demo' = 'col'")["n"] == 0
