"""Parámetros del normalizador para los tests de ETL (corte 26).

El normalizador usa los envases, marcas y abreviaturas de la base. Los tests no leen los de la base
de desarrollo (el dueño los edita desde el panel): se crea una base descartable, se le aplican las
migraciones (que traen la carga inicial) y de ahí se leen los parámetros. Se borra al terminar.
"""

import asyncio
import uuid
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import pytest

from etl.comun.catalogo import database_url
from etl.comun.parametros import fijar_parametros, leer_parametros

RAIZ = Path(__file__).resolve().parents[2]
EXTENSIONES = ("postgis", "pg_trgm", "unaccent")


def _con_base(url: str, nombre: str) -> str:
    return urlunsplit(urlsplit(url)._replace(path=f"/{nombre}"))


async def _parametros_de_migraciones():
    url = database_url()
    nombre = f"almacenero_test_etl_{uuid.uuid4().hex[:8]}"
    admin = await asyncpg.connect(_con_base(url, "postgres"))
    try:
        await admin.execute(f'create database "{nombre}"')
        conn = await asyncpg.connect(_con_base(url, nombre))
        try:
            for ext in EXTENSIONES:
                await conn.execute(f'create extension if not exists "{ext}"')
            for archivo in sorted((RAIZ / "supabase" / "migrations").glob("*.sql")):
                await conn.execute(archivo.read_text())
            return await leer_parametros(conn)
        finally:
            await conn.close()
    finally:
        await admin.execute(f'drop database if exists "{nombre}" with (force)')
        await admin.close()


@pytest.fixture(scope="session", autouse=True)
def parametros_del_normalizador():
    fijar_parametros(asyncio.run(_parametros_de_migraciones()))
    yield
    fijar_parametros(None)
