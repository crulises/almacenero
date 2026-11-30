"""Clasificación del catálogo (corte 25): `sin_categoria`, asignar/quitar en masa y categorías
al alta o a la sugerencia. Contra Postgres real."""

import pytest

from tests.conftest import make_token
from tests.db import fila, hacer_rol, sql

P = "77900025"  # prefijo de los EAN de estos tests (+ 5 dígitos)
EANS = [f"{P}{i:05d}" for i in range(1, 7)]


def _limpiar():
    sql("delete from sugerencias_catalogo where ean like '77900025%'")
    sql("delete from categorias where nombre like 'cl-%'")
    sql("delete from productos_canonicos where ean like '77900025%'")


@pytest.fixture(autouse=True)
def productos():
    _limpiar()
    # 1 y 2: «queso»; 3: descartado; 4-6: otros. Distintos estados para ver que no cambian.
    filas = [
        (EANS[0], "Queso Cremoso Sancor 1 kg", "Sancor", "completo", []),
        (EANS[1], "Queso Rallado La Paulina 40 g", "La Paulina", "parcial", ["sin_tamano"]),
        (EANS[2], "Queso", None, "descartado", ["muy_incompleto"]),
        (EANS[3], "Gaseosa Cola Marca 2 l", "Marca", "completo", []),
        (EANS[4], "Fideos Tallarin Marca 500 g", "Marca", "completo", []),
        (EANS[5], "Aceite Girasol Otra 900 ml", "Otra", "dudoso", ["abreviado"]),
    ]
    for ean, nombre, marca, estado, motivos in filas:
        sql(
            "insert into productos_canonicos (ean, nombre, marca, origen, calidad, estado_calidad,"
            " calidad_motivos) values ($1, $2, $3, 'sepa', 60, $4, $5::text[])",
            ean,
            nombre,
            marca,
            estado,
            motivos,
        )
    yield
    _limpiar()


@pytest.fixture
def admin(client):
    h = {"Authorization": f"Bearer {make_token()}"}
    hacer_rol(client.get("/v1/me", headers=h).json()["id"], "admin")
    return h


def _cat(client, admin, nombre="cl-Lácteos"):
    r = client.post("/v1/admin/categorias", headers=admin, json={"nombre": nombre})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _lista(client, admin, **params):
    params.setdefault("q", P)
    r = client.get("/v1/admin/productos", headers=admin, params={**params, "limit": 200})
    assert r.status_code == 200, r.text
    return r.json()


def _eans(pagina):
    return sorted(i["ean"] for i in pagina["items"])


def _asignar(client, admin, cid, cuerpo, accion="asignar"):
    return client.post(f"/v1/admin/categorias/{cid}/{accion}", headers=admin, json=cuerpo)


def _tiene(ean, cid) -> bool:
    return bool(
        fila(
            "select 1 as x from productos_categorias pc join productos_canonicos p "
            "on p.id = pc.producto_id where p.ean = $1 and pc.categoria_id = $2::uuid",
            ean,
            cid,
        )
    )


# ------------------------------------------------------------------ sin_categoria


def test_sin_categoria_es_un_motivo_calculado_y_filtrable(client, admin):
    cid = _cat(client, admin)
    sql(
        "insert into productos_categorias select id, $1::uuid from productos_canonicos "
        "where ean = $2",
        cid,
        EANS[0],
    )
    sin = _lista(client, admin, motivo="sin_categoria")
    assert EANS[0] not in _eans(sin) and len(sin["items"]) == 5
    todos = {i["ean"]: i for i in _lista(client, admin)["items"]}
    assert todos[EANS[0]]["sin_categoria"] is False
    assert todos[EANS[0]]["categorias"][0]["nombre"] == "cl-Lácteos"
    assert todos[EANS[1]]["sin_categoria"] is True and todos[EANS[1]]["categorias"] == []


def test_sin_categoria_no_toca_la_calidad_ni_los_motivos_guardados(client, admin):
    p = {i["ean"]: i for i in _lista(client, admin)["items"]}
    assert p[EANS[0]]["estado_calidad"] == "completo"
    assert p[EANS[1]]["calidad_motivos"] == ["sin_tamano"]  # sin `sin_categoria` guardado
    assert fila("select calidad_motivos from productos_canonicos where ean = $1", EANS[0])[0] == []


def test_tablero_cuenta_sin_categoria(client, admin):
    antes = client.get("/v1/admin/catalogo/calidad", headers=admin).json()["por_motivo"]
    cid = _cat(client, admin)
    _asignar(client, admin, cid, {"modo": "eans", "eans": [EANS[0]]})
    despues = client.get("/v1/admin/catalogo/calidad", headers=admin).json()["por_motivo"]
    assert despues["sin_categoria"] == antes["sin_categoria"] - 1


def test_la_lista_marca_los_que_ya_estan_en_la_categoria(client, admin):
    cid = _cat(client, admin)
    _asignar(client, admin, cid, {"modo": "eans", "eans": [EANS[0]]})
    items = {i["ean"]: i for i in _lista(client, admin, categoria_id=cid)["items"]}
    assert items[EANS[0]]["ya_en_categoria"] is True
    assert items[EANS[1]]["ya_en_categoria"] is False
    excl = _lista(client, admin, sin_esta_categoria=cid)
    assert EANS[0] not in _eans(excl) and EANS[1] in _eans(excl)


def test_filtro_por_marca(client, admin):
    assert _eans(_lista(client, admin, marca="marca")) == [EANS[3], EANS[4]]


# ---------------------------------------------------------------- masa: por EANs


def test_asignar_por_eans_es_idempotente_y_aditivo(client, admin):
    a, b = _cat(client, admin, "cl-A"), _cat(client, admin, "cl-B")
    r = _asignar(client, admin, a, {"modo": "eans", "eans": [EANS[0], EANS[1]]})
    assert r.status_code == 200, r.text
    assert r.json() == {"encontrados": 2, "afectados": 2, "sin_cambio": 0, "no_encontrados": []}
    _asignar(client, admin, b, {"modo": "eans", "eans": [EANS[0]]})
    r = _asignar(client, admin, a, {"modo": "eans", "eans": [EANS[0], EANS[2]]})
    assert r.json()["afectados"] == 1 and r.json()["sin_cambio"] == 1  # el 0 ya estaba
    assert _tiene(EANS[0], a) and _tiene(EANS[0], b) and _tiene(EANS[2], a)  # descartado entra


def test_eans_se_limpian_deduplican_y_se_informan_los_que_no_existen(client, admin):
    cid = _cat(client, admin)
    r = _asignar(
        client,
        admin,
        cid,
        {"modo": "eans", "eans": [f" {EANS[0]} ", EANS[0], "", "7790002599999", "no-es-ean"]},
    )
    j = r.json()
    assert j["encontrados"] == 1 and j["afectados"] == 1
    assert sorted(j["no_encontrados"]) == ["7790002599999", "no-es-ean"]


def test_eans_tope_y_vacio(client, admin):
    cid = _cat(client, admin)
    muchos = [f"1{i:012d}" for i in range(5001)]
    assert _asignar(client, admin, cid, {"modo": "eans", "eans": muchos}).status_code == 422
    assert _asignar(client, admin, cid, {"modo": "eans", "eans": []}).status_code == 422
    assert _asignar(client, admin, cid, {"modo": "eans", "eans": [" "]}).status_code == 422


def test_quitar_por_eans(client, admin):
    cid = _cat(client, admin)
    _asignar(client, admin, cid, {"modo": "eans", "eans": [EANS[0], EANS[1]]})
    r = _asignar(client, admin, cid, {"modo": "eans", "eans": [EANS[0], EANS[3]]}, "quitar")
    assert r.json()["afectados"] == 1 and r.json()["sin_cambio"] == 1  # el 3 no la tenía
    assert not _tiene(EANS[0], cid) and _tiene(EANS[1], cid)


# --------------------------------------------------------------- masa: por filtro


def test_asignar_por_filtro_con_exclusiones_incluye_descartados(client, admin):
    cid = _cat(client, admin)
    r = _asignar(
        client,
        admin,
        cid,
        {"modo": "query", "filtros": {"q": "queso"}, "excluir_eans": [EANS[1]]},
    )
    assert r.status_code == 200, r.text
    assert r.json()["afectados"] == 2  # queso 1 y el descartado 3; el 2 se excluyó
    assert _tiene(EANS[0], cid) and _tiene(EANS[2], cid) and not _tiene(EANS[1], cid)


def test_filtro_igual_que_la_lista(client, admin):
    cid = _cat(client, admin)
    filtros = {"q": P, "estado": "completo", "sin_categoria": True}
    esperado = _eans(_lista(client, admin, estado="completo", motivo="sin_categoria"))
    r = _asignar(client, admin, cid, {"modo": "query", "filtros": filtros})
    assert r.json()["afectados"] == len(esperado) == 3
    for e in esperado:
        assert _tiene(e, cid)


def test_quitar_por_filtro(client, admin):
    cid = _cat(client, admin)
    _asignar(client, admin, cid, {"modo": "query", "filtros": {"q": P}})
    r = _asignar(client, admin, cid, {"modo": "query", "filtros": {"q": "queso"}}, "quitar")
    assert r.json()["afectados"] == 3
    assert not _tiene(EANS[0], cid) and _tiene(EANS[3], cid)


def test_filtro_vacio_no_se_cae(client, admin):
    cid = _cat(client, admin)
    r = _asignar(client, admin, cid, {"modo": "query", "filtros": {}})
    assert r.status_code == 200 and r.json()["afectados"] >= 6
    sql("delete from productos_categorias where categoria_id = $1::uuid", cid)


def test_masa_audita_una_sola_vez_y_exige_permiso(client, admin):
    cid = _cat(client, admin)
    n0 = fila("select count(*) from auditoria_admin where entidad = 'categoria'")[0]
    _asignar(client, admin, cid, {"modo": "eans", "eans": EANS[:4]})
    n1 = fila("select count(*) from auditoria_admin where entidad = 'categoria'")[0]
    assert n1 == n0 + 1
    a = fila(
        "select accion, despues::text as d from auditoria_admin order by created_at desc limit 1"
    )
    assert a["accion"] == "categoria.asignar_masa" and '"afectados": 4' in a["d"]
    comun = {"Authorization": f"Bearer {make_token()}"}
    r = _asignar(client, comun, cid, {"modo": "eans", "eans": [EANS[0]]})
    assert r.status_code == 403


def test_categoria_inexistente_da_404(client, admin):
    r = _asignar(
        client, admin, "00000000-0000-0000-0000-000000000000", {"modo": "eans", "eans": [EANS[0]]}
    )
    assert r.status_code == 404


# ------------------------------------------------- categorías al alta / sugerencia


def test_alta_admin_con_categorias(client, admin):
    cid = _cat(client, admin)
    ean = f"{P}99001"
    r = client.post(
        "/v1/admin/productos",
        headers=admin,
        json={"ean": ean, "nombre": "Queso Nuevo Marca 200 g", "categoria_ids": [cid]},
    )
    assert r.status_code == 201, r.text
    assert r.json()["categorias"][0]["id"] == cid and r.json()["sin_categoria"] is False
    assert _tiene(ean, cid)


def test_alta_admin_con_categoria_inexistente_da_422_y_no_crea(client, admin):
    ean = f"{P}99002"
    r = client.post(
        "/v1/admin/productos",
        headers=admin,
        json={
            "ean": ean,
            "nombre": "Queso Nuevo Marca 200 g",
            "categoria_ids": ["00000000-0000-0000-0000-000000000000"],
        },
    )
    assert r.status_code == 422
    assert fila("select 1 as x from productos_canonicos where ean = $1", ean) is None


def test_alta_sin_categorias_sigue_igual(client, admin):
    r = client.post(
        "/v1/admin/productos",
        headers=admin,
        json={"ean": f"{P}99003", "nombre": "Queso Nuevo Marca 200 g"},
    )
    assert r.status_code == 201 and r.json()["sin_categoria"] is True


@pytest.fixture
def moderador(client):
    h = {"Authorization": f"Bearer {make_token()}"}
    hacer_rol(client.get("/v1/me", headers=h).json()["id"], "moderador")
    return h


def test_sugerir_alta_con_categorias_y_aprobar(client, admin, moderador):
    cid = _cat(client, admin)
    ean = f"{P}99004"
    r = client.post(
        "/v1/catalogo/sugerencias",
        headers=moderador,
        json={"ean": ean, "nombre": "Queso Sugerido Marca 1 kg", "categoria_ids": [cid]},
    )
    assert r.status_code == 201, r.text
    assert r.json()["categorias"] == [{"id": cid, "nombre": "cl-Lácteos"}]
    sid = r.json()["id"]
    cola = client.get("/v1/admin/sugerencias", headers=admin, params={"q": ean}).json()
    assert cola["items"][0]["categorias"][0]["nombre"] == "cl-Lácteos"
    assert client.post(f"/v1/admin/sugerencias/{sid}/aprobar", headers=admin).status_code == 200
    assert _tiene(ean, cid)


def test_sugerir_solo_categoria_a_un_producto_existente(client, admin, moderador):
    cid = _cat(client, admin)
    r = client.post(
        "/v1/catalogo/sugerencias",
        headers=moderador,
        json={"ean": EANS[0], "categoria_ids": [cid]},
    )
    assert r.status_code == 201, r.text
    client.post(f"/v1/admin/sugerencias/{r.json()['id']}/aprobar", headers=admin)
    assert _tiene(EANS[0], cid)
    # Ya la tiene: no es un cambio.
    r = client.post(
        "/v1/catalogo/sugerencias",
        headers=moderador,
        json={"ean": EANS[0], "categoria_ids": [cid]},
    )
    assert r.status_code == 422


def test_sugerir_con_categoria_inexistente_da_422(client, moderador):
    r = client.post(
        "/v1/catalogo/sugerencias",
        headers=moderador,
        json={
            "ean": EANS[0],
            "categoria_ids": ["00000000-0000-0000-0000-000000000000"],
        },
    )
    assert r.status_code == 422


def test_aprobar_con_categoria_borrada_se_ignora_y_se_avisa(client, admin, moderador):
    cid = _cat(client, admin, "cl-Efimera")
    r = client.post(
        "/v1/catalogo/sugerencias",
        headers=moderador,
        json={"ean": EANS[3], "nombre": "Gaseosa Cola Marca 2,25 l", "categoria_ids": [cid]},
    )
    sid = r.json()["id"]
    assert client.delete(f"/v1/admin/categorias/{cid}", headers=admin).status_code == 204
    r = client.post(f"/v1/admin/sugerencias/{sid}/aprobar", headers=admin)
    assert r.status_code == 200, r.text
    nota = fila(
        "select nota from auditoria_admin where accion = 'sugerencia.aprobar' "
        "order by created_at desc limit 1"
    )[0]
    assert "categoría" in nota
