"""ABM de categorías en el panel (`/v1/admin/categorias`, corte 23)."""

import pytest

from tests.conftest import make_token
from tests.db import fila, hacer_admin, sql

EAN = "7790000230101"


@pytest.fixture(autouse=True)
def _limpiar():
    yield
    sql("delete from acontecimientos where texto like 'cat-%'")
    sql("delete from categorias where nombre like 'cat-%'")
    sql("delete from productos_canonicos where ean like '77900002301%'")


@pytest.fixture
def admin(client):
    headers = {"Authorization": f"Bearer {make_token()}"}
    hacer_admin(client.get("/v1/me", headers=headers).json()["id"])
    return headers


def _crear(client, admin, nombre):
    r = client.post("/v1/admin/categorias", headers=admin, json={"nombre": nombre})
    assert r.status_code == 201, r.text
    return r.json()


def test_crear_listar_renombrar_borrar(client, admin):
    c = _crear(client, admin, "  cat-Bebidas ")
    assert c["nombre"] == "cat-Bebidas" and c["productos"] == 0 and c["acontecimientos"] == 0
    lista = client.get("/v1/admin/categorias", headers=admin).json()
    assert c["id"] in [x["id"] for x in lista]
    r = client.patch(f"/v1/admin/categorias/{c['id']}", headers=admin, json={"nombre": "cat-Jugos"})
    assert r.status_code == 200 and r.json()["nombre"] == "cat-Jugos"
    assert client.delete(f"/v1/admin/categorias/{c['id']}", headers=admin).status_code == 204
    assert client.delete(f"/v1/admin/categorias/{c['id']}", headers=admin).status_code == 404


def test_nombre_repetido_da_409_aunque_cambie_la_capitalizacion(client, admin):
    _crear(client, admin, "cat-Lácteos")
    r = client.post("/v1/admin/categorias", headers=admin, json={"nombre": "CAT-LÁCTEOS"})
    assert r.status_code == 409
    otra = _crear(client, admin, "cat-Otra")
    r = client.patch(
        f"/v1/admin/categorias/{otra['id']}", headers=admin, json={"nombre": "cat-lácteos"}
    )
    assert r.status_code == 409


def test_nombre_vacio_o_largo_da_422(client, admin):
    for n in ["   ", "x" * 61]:
        r = client.post("/v1/admin/categorias", headers=admin, json={"nombre": n})
        assert r.status_code == 422


def test_usuario_comun_recibe_403(client):
    h = {"Authorization": f"Bearer {make_token()}"}
    assert client.get("/v1/admin/categorias", headers=h).status_code == 403


def test_borrar_con_acontecimiento_da_409_y_no_borra(client, admin):
    c = _crear(client, admin, "cat-Combustibles")
    sql("insert into acontecimientos (fecha, texto) values ('2026-11-20', 'cat-suba')")
    sql(
        "insert into acontecimientos_categorias select a.id, $1::uuid from acontecimientos a "
        "where a.texto = 'cat-suba'",
        c["id"],
    )
    r = client.delete(f"/v1/admin/categorias/{c['id']}", headers=admin)
    assert r.status_code == 409 and "1 acontecimiento" in r.json()["detail"]
    assert fila("select 1 as x from categorias where id = $1::uuid", c["id"])
    lista = client.get("/v1/admin/categorias", headers=admin).json()
    assert next(x for x in lista if x["id"] == c["id"])["acontecimientos"] == 1


def test_borrar_en_carrera_con_un_acontecimiento_nuevo_da_409(client, admin, monkeypatch):
    """Si entre el chequeo y el borrado alguien acota un acontecimiento a la categoría, la
    llave foránea frena el borrado y la respuesta es 409, no 500."""
    from app.services import categorias

    c = _crear(client, admin, "cat-Carrera")
    sql("insert into acontecimientos (fecha, texto) values ('2026-11-20', 'cat-carrera')")
    sql(
        "insert into acontecimientos_categorias select a.id, $1::uuid from acontecimientos a "
        "where a.texto = 'cat-carrera'",
        c["id"],
    )
    original = categorias._una

    async def _sin_acontecimientos(conn, categoria_id):
        return {**dict(await original(conn, categoria_id)), "acontecimientos": 0}

    monkeypatch.setattr(categorias, "_una", _sin_acontecimientos)
    r = client.delete(f"/v1/admin/categorias/{c['id']}", headers=admin)
    assert r.status_code == 409
    assert fila("select 1 as x from categorias where id = $1::uuid", c["id"])


def test_productos_de_la_categoria_paginados(client, admin):
    c = _crear(client, admin, "cat-Con productos")
    for i in range(3):
        sql(
            "insert into productos_canonicos (ean, nombre, origen) values ($1, $2, 'manual')",
            f"{EAN[:-1]}{i}",
            f"Producto {i}",
        )
    sql(
        "insert into productos_categorias select p.id, $1::uuid from productos_canonicos p "
        "where p.ean like '77900002301%'",
        c["id"],
    )
    r = client.get(f"/v1/admin/categorias/{c['id']}/productos?limit=2", headers=admin)
    assert r.status_code == 200
    d = r.json()
    assert d["total"] == 3 and len(d["items"]) == 2 and "ean" in d["items"][0]
    lista = client.get("/v1/admin/categorias", headers=admin).json()
    assert next(x for x in lista if x["id"] == c["id"])["productos"] == 3
    assert client.get(
        f"/v1/admin/categorias/{c['id']}/productos?limit=2&offset=2", headers=admin
    ).json()["items"][0]["ean"]


def test_deja_rastro_en_auditoria(client, admin):
    c = _crear(client, admin, "cat-Auditada")
    client.patch(
        f"/v1/admin/categorias/{c['id']}", headers=admin, json={"nombre": "cat-Auditada 2"}
    )
    client.delete(f"/v1/admin/categorias/{c['id']}", headers=admin)
    acciones = [
        r
        for r in ("categoria.crear", "categoria.renombrar", "categoria.borrar")
        if fila(
            "select 1 as x from auditoria_admin where accion = $1 and entidad_id = $2", r, c["id"]
        )
    ]
    assert acciones == ["categoria.crear", "categoria.renombrar", "categoria.borrar"]


def _producto(client, admin, sufijo="9"):
    ean = f"{EAN[:-1]}{sufijo}"
    sql(
        "insert into productos_canonicos (ean, nombre, origen) "
        "values ($1, 'Producto de prueba', 'manual')",
        ean,
    )
    return client.get(f"/v1/admin/productos/por-ean/{ean}", headers=admin).json()


def test_asignar_categorias_a_un_producto_desde_la_ficha(client, admin):
    p = _producto(client, admin)
    assert p["categorias"] == []
    c1, c2 = _crear(client, admin, "cat-Uno"), _crear(client, admin, "cat-Dos")
    r = client.put(
        f"/v1/admin/productos/{p['id']}/categorias",
        headers=admin,
        json={"categoria_ids": [c1["id"], c2["id"], c1["id"]]},
    )
    assert r.status_code == 200, r.text
    assert sorted(c["nombre"] for c in r.json()) == ["cat-Dos", "cat-Uno"]
    ficha = client.get(f"/v1/admin/productos/{p['id']}", headers=admin).json()
    assert sorted(c["nombre"] for c in ficha["categorias"]) == ["cat-Dos", "cat-Uno"]
    # Reemplaza el conjunto; vacío = sin categorías.
    r = client.put(
        f"/v1/admin/productos/{p['id']}/categorias",
        headers=admin,
        json={"categoria_ids": [c2["id"]]},
    )
    assert [c["nombre"] for c in r.json()] == ["cat-Dos"]
    r = client.put(
        f"/v1/admin/productos/{p['id']}/categorias", headers=admin, json={"categoria_ids": []}
    )
    assert r.json() == []
    n = fila(
        "select count(*) as n from auditoria_admin where entidad = 'producto' "
        "and entidad_id = $1 and accion = 'producto.categorias'",
        p["id"],
    )["n"]
    assert n == 3


def test_asignar_categoria_inexistente_da_422_y_producto_inexistente_404(client, admin):
    p = _producto(client, admin)
    r = client.put(
        f"/v1/admin/productos/{p['id']}/categorias",
        headers=admin,
        json={"categoria_ids": ["00000000-0000-0000-0000-000000000001"]},
    )
    assert r.status_code == 422
    r = client.put(
        "/v1/admin/productos/00000000-0000-0000-0000-000000000001/categorias",
        headers=admin,
        json={"categoria_ids": []},
    )
    assert r.status_code == 404


def test_usuario_comun_no_asigna_categorias(client):
    h = {"Authorization": f"Bearer {make_token()}"}
    r = client.put(
        "/v1/admin/productos/00000000-0000-0000-0000-000000000001/categorias",
        headers=h,
        json={"categoria_ids": []},
    )
    assert r.status_code == 403
