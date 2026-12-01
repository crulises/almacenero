"""Parámetros del normalizador editables (corte 26). Contra Postgres real."""

import pytest

from tests.conftest import make_token
from tests.db import fila, hacer_rol, sql

BASE = "/v1/admin/parametros"


@pytest.fixture(autouse=True)
def limpio():
    def limpiar():
        sql("delete from tipos_envase where nombre like 'zz-%'")
        sql("delete from marcas_alias where clave like 'zz%'")
        sql("delete from marcas_prioritarias where marca like 'zz-%'")
        sql("delete from abreviaturas where token like 'zz%'")
        sql("delete from productos_canonicos where ean = '77900026001'")

    limpiar()
    yield
    limpiar()


@pytest.fixture
def admin(client):
    h = {"Authorization": f"Bearer {make_token()}"}
    hacer_rol(client.get("/v1/me", headers=h).json()["id"], "admin")
    return h


def test_la_carga_inicial_esta_en_la_base(client, admin):
    envases = client.get(f"{BASE}/envases", headers=admin).json()
    botella = next(t for t in envases if t["nombre"] == "botella")
    assert {"bot", "botella"} <= {c["codigo"] for c in botella["codigos"]}
    assert client.get(f"{BASE}/marcas?limit=1", headers=admin).json()["total"] > 1000
    ab = client.get(f"{BASE}/abreviaturas?tipo=ambigua", headers=admin).json()
    assert {"desc", "cep"} <= {a["token"] for a in ab}
    assert client.get(f"{BASE}/marcas-prioritarias", headers=admin).json()


def test_permisos(client, admin):
    comun = {"Authorization": f"Bearer {make_token()}"}
    assert client.get(f"{BASE}/estado", headers=comun).status_code == 403
    assert client.post(f"{BASE}/envases", json={"nombre": "zz-a"}, headers=comun).status_code == 403


def test_envases_tipo_y_codigos(client, admin):
    t = client.post(f"{BASE}/envases", json={"nombre": "zz-tarro"}, headers=admin)
    assert t.status_code == 201
    tid = t.json()["id"]
    assert (
        client.post(f"{BASE}/envases", json={"nombre": "ZZ-TARRO"}, headers=admin).status_code
        == 409
    )
    c = client.post(
        f"{BASE}/envases/{tid}/codigos", json={"codigo": " ZZ-Tar ", "en_nombre": 1}, headers=admin
    )
    assert c.status_code == 201 and c.json()["codigo"] == "zz-tar"
    assert (
        client.post(
            f"{BASE}/envases/{tid}/codigos", json={"codigo": "zz-tar"}, headers=admin
        ).status_code
        == 409
    )
    cid = c.json()["id"]
    r = client.put(
        f"{BASE}/envases/codigos/{cid}", json={"codigo": "zz-tar", "en_nombre": 2}, headers=admin
    )
    assert r.json()["en_nombre"] == 2
    assert (
        client.put(f"{BASE}/envases/{tid}", json={"nombre": "zz-tarro2"}, headers=admin).status_code
        == 200
    )
    assert "zz-tarro2" in client.get("/v1/admin/catalogo/envases", headers=admin).json()
    # al borrar el tipo se van sus códigos
    assert client.delete(f"{BASE}/envases/{tid}", headers=admin).status_code == 204
    assert fila("select count(*) as n from envases_codigos where codigo = 'zz-tar'")["n"] == 0
    assert (
        client.post(
            f"{BASE}/envases/{tid}/codigos", json={"codigo": "zz-x"}, headers=admin
        ).status_code
        == 422
    )


def test_envase_cuenta_los_productos_que_lo_usan(client, admin):
    tid = client.post(f"{BASE}/envases", json={"nombre": "zz-uso"}, headers=admin).json()["id"]
    sql(
        "insert into productos_canonicos (ean, nombre, origen, presentacion) "
        "values ('77900026001', 'Cosa', 'sepa', 'ZZ-Uso')"
    )
    tipo = next(t for t in client.get(f"{BASE}/envases", headers=admin).json() if t["id"] == tid)
    assert tipo["productos"] == 1


def test_marcas_alta_clave_unica_busqueda_y_baja(client, admin):
    r = client.post(
        f"{BASE}/marcas", json={"alias": "ZZ Ñandú.", "marca": "Zz Ñandú"}, headers=admin
    )
    assert r.status_code == 201
    assert fila("select clave from marcas_alias where alias = 'ZZ Ñandú.'")["clave"] == "zznandu"
    # misma clave (sin acentos, mayúsculas ni signos): conflicto
    dup = client.post(f"{BASE}/marcas", json={"alias": "zz nandu", "marca": "Otra"}, headers=admin)
    assert dup.status_code == 409
    assert (
        client.post(
            f"{BASE}/marcas", json={"alias": "!!!", "marca": "X"}, headers=admin
        ).status_code
        == 422
    )
    q = client.get(f"{BASE}/marcas?q=zz%20n", headers=admin).json()
    assert q["total"] == 1 and q["items"][0]["marca"] == "Zz Ñandú"
    mid = r.json()["id"]
    r2 = client.put(
        f"{BASE}/marcas/{mid}", json={"alias": "zz nandu", "marca": "Zz"}, headers=admin
    )
    assert r2.json()["marca"] == "Zz"
    assert client.delete(f"{BASE}/marcas/{mid}", headers=admin).status_code == 204
    assert client.delete(f"{BASE}/marcas/{mid}", headers=admin).status_code == 404


def test_autocompletado_de_marcas_incluye_las_de_parametros(client, admin):
    client.post(f"{BASE}/marcas", json={"alias": "zzalias", "marca": "Zzmarca"}, headers=admin)
    r = client.get("/v1/admin/catalogo/marcas?q=zzm", headers=admin)
    assert r.json() == ["Zzmarca"]


def test_marcas_prioritarias(client, admin):
    r = client.post(f"{BASE}/marcas-prioritarias", json={"marca": "zz-Marca"}, headers=admin)
    assert r.status_code == 201
    dup = client.post(f"{BASE}/marcas-prioritarias", json={"marca": "zz-Marca"}, headers=admin)
    assert dup.status_code == 409
    assert (
        client.delete(f"{BASE}/marcas-prioritarias/{r.json()['id']}", headers=admin).status_code
        == 204
    )


def test_abreviaturas_inequivoca_contexto_y_ambigua(client, admin):
    ok = client.post(
        f"{BASE}/abreviaturas", json={"token": " ZZab ", "expansion": "algo"}, headers=admin
    )
    assert ok.status_code == 201 and ok.json()["token"] == "zzab"
    ctx = client.post(
        f"{BASE}/abreviaturas",
        json={"token": "zzcx", "expansion": "algo", "contexto": "a|b+c"},
        headers=admin,
    )
    amb = client.post(
        f"{BASE}/abreviaturas", json={"token": "zzam", "ambigua": True}, headers=admin
    )
    assert ctx.status_code == 201 and amb.status_code == 201
    tokens = lambda tipo: {  # noqa: E731
        a["token"]
        for a in client.get(f"{BASE}/abreviaturas?q=zz&tipo={tipo}", headers=admin).json()
    }
    assert tokens("inequivoca") == {"zzab"}
    assert tokens("contexto") == {"zzcx"}
    assert tokens("ambigua") == {"zzam"}
    # ni expansión ni ambigua; contexto sin expansión; duplicado
    assert (
        client.post(f"{BASE}/abreviaturas", json={"token": "zzn"}, headers=admin).status_code == 422
    )
    assert (
        client.post(
            f"{BASE}/abreviaturas",
            json={"token": "zzn", "ambigua": True, "contexto": "x"},
            headers=admin,
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"{BASE}/abreviaturas", json={"token": "zzab", "ambigua": True}, headers=admin
        ).status_code
        == 409
    )
    aid = ok.json()["id"]
    r = client.put(
        f"{BASE}/abreviaturas/{aid}", json={"token": "zzab", "expansion": "otra"}, headers=admin
    )
    assert r.json()["expansion"] == "otra"
    assert client.delete(f"{BASE}/abreviaturas/{aid}", headers=admin).status_code == 204


def test_cada_cambio_se_audita_y_marca_pendiente(client, admin):
    sql("update parametros_estado set modificado_en = null")
    assert client.get(f"{BASE}/estado", headers=admin).json()["pendiente"] is False
    r = client.post(f"{BASE}/marcas-prioritarias", json={"marca": "zz-Aud"}, headers=admin)
    a = fila(
        "select accion, entidad, despues::text as d from auditoria_admin "
        "order by created_at desc limit 1"
    )
    assert a["accion"] == "parametro.marcas_prioritarias.crear" and a["entidad"] == "parametro"
    assert "zz-Aud" in a["d"]
    assert r.status_code == 201
    e = client.get(f"{BASE}/estado", headers=admin).json()
    assert e["pendiente"] is True and e["modificado_en"]


def test_deja_de_estar_pendiente_tras_renormalizar_aplicando(client, admin):
    client.post(f"{BASE}/marcas-prioritarias", json={"marca": "zz-Pend"}, headers=admin)
    assert client.get(f"{BASE}/estado", headers=admin).json()["pendiente"] is True
    sql("delete from etl_ejecuciones where etl = 'catalogo_renormalizar'")
    sql(
        "insert into etl_ejecuciones (etl, parametros, estado, ejecutor, iniciado_en, "
        "terminado_en) "
        "values ('catalogo_renormalizar', '{\"aplicar\": false}', 'ok', 'local', now(), now())"
    )
    assert client.get(f"{BASE}/estado", headers=admin).json()["pendiente"] is True  # simulacro
    sql(
        "insert into etl_ejecuciones (etl, parametros, estado, ejecutor, iniciado_en, "
        "terminado_en) "
        "values ('catalogo_renormalizar', '{\"aplicar\": true}', 'ok', 'local', "
        "now() + interval '1 second', now() + interval '2 seconds')"
    )
    assert client.get(f"{BASE}/estado", headers=admin).json()["pendiente"] is False
    sql("delete from etl_ejecuciones where etl = 'catalogo_renormalizar'")
