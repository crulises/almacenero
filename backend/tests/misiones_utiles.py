"""Armado de datos para los tests de misiones (usuarios, locales, productos, eventos)."""

import asyncio
import json
import uuid

import asyncpg

from app.config import get_settings
from tests.conftest import make_token
from tests.db import sql

PREFIJO = "7790000099"  # EANs de estos tests: 7790000099NNN


def ean(n: int) -> str:
    return f"{PREFIJO}{n:03d}"


def conectar_y_correr(fn):
    """Corre `fn(conn)` (corrutina) con una conexión propia; devuelve su resultado."""

    async def run():
        conn = await asyncpg.connect(get_settings().database_url)
        try:
            return await fn(conn)
        finally:
            await conn.close()

    return asyncio.run(run())


def usuario(client, *, antiguo: bool = True, karma: int = 0) -> tuple[str, dict]:
    """Un usuario nuevo (id, headers). `antiguo` lo hace de hace una semana para que cuente."""
    h = {"Authorization": f"Bearer {make_token()}"}
    uid = client.get("/v1/me", headers=h).json()["id"]
    if antiguo:
        sql("update usuarios set created_at = now() - interval '7 days' where id = $1::uuid", uid)
    if karma:
        sql(
            "select set_config('app.karma_write','on',false); "
            "update usuarios set karma = $2 where id = $1::uuid",
            uid,
            karma,
        )
    return uid, h


def local(*, habilitado: bool = True, lat: float = -34.6, lng: float = -58.4) -> str:
    nombre = f"mis-{uuid.uuid4().hex[:8]}"
    sql(
        "insert into locales (nombre, ubicacion, verificado, misiones_habilitadas) "
        "values ($1, st_makepoint($3::float8, $2::float8)::geography, true, $4)",
        nombre,
        lat,
        lng,
        habilitado,
    )
    return conectar_y_correr(
        lambda c: c.fetchval("select id::text from locales where nombre = $1", nombre)
    )


def producto(n: int, nombre: str | None = None) -> str:
    sql(
        "insert into productos_canonicos (ean, nombre, origen) values ($1, $2, 'manual') "
        "on conflict do nothing",
        ean(n),
        nombre or f"Producto mis {n}",
    )
    return ean(n)


def escanear(uid: str, un_ean: str, *, veces: int = 1, encontrado: bool = True, dias: int = 1):
    for _ in range(veces):
        sql(
            "insert into eventos (tipo, usuario_id, entidad, entidad_ref, datos, ocurrio_en) "
            "values ('producto.escaneado', $1::uuid, 'producto', $2, $3::jsonb, "
            "now() - make_interval(days => $4))",
            uid,
            un_ean,
            json.dumps({"ean": un_ean, "encontrado": encontrado}),
            dias,
        )


def precio(un_ean: str, local_id: str, valor: str = "100", *, hace_dias: int = 0, uid: str):
    sql(
        "insert into precios (producto_canonico_id, local_id, precio, fecha, user_id) "
        "select p.id, $2::uuid, $3::numeric, now() - make_interval(days => $4), $5::uuid "
        "from productos_canonicos p where p.ean = $1",
        un_ean,
        local_id,
        valor,
        hace_dias,
        uid,
    )


def limpiar():
    sql("delete from eventos where entidad_ref like $1", f"{PREFIJO}%")
    sql(
        "delete from precios where producto_canonico_id in "
        "(select id from productos_canonicos where ean like $1)",
        f"{PREFIJO}%",
    )
    sql("delete from locales where nombre like 'mis-%'")
    sql("delete from productos_canonicos where ean like $1", f"{PREFIJO}%")
