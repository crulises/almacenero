"""Categorías (rubros) desde el panel: `/v1/admin/categorias` (corte 23)."""

from uuid import UUID

import asyncpg
from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel

from app.api.v1.admin.paginas import Pagina
from app.auth import Usuario
from app.db import get_pool
from app.services import categorias
from app.services.permisos import exigir

router = APIRouter(tags=["admin"])


class CategoriaOut(BaseModel):
    id: UUID
    nombre: str
    productos: int
    acontecimientos: int


class CategoriaChicaOut(BaseModel):
    id: UUID
    nombre: str


class CategoriasDeProductoIn(BaseModel):
    categoria_ids: list[UUID]


class CategoriaIn(BaseModel):
    nombre: str


class ProductoDeCategoriaOut(BaseModel):
    ean: str
    nombre: str
    marca: str | None = None


@router.get("/categorias", response_model=list[CategoriaOut])
async def listar(
    _: Usuario = Depends(exigir("categoria.editar")), pool: asyncpg.Pool = Depends(get_pool)
) -> list[CategoriaOut]:
    return [CategoriaOut(**dict(r)) for r in await categorias.listar(pool)]


@router.post("/categorias", response_model=CategoriaOut, status_code=201)
async def crear(
    body: CategoriaIn,
    admin: Usuario = Depends(exigir("categoria.editar")),
    pool: asyncpg.Pool = Depends(get_pool),
) -> CategoriaOut:
    return CategoriaOut(**dict(await categorias.crear(pool, admin.id, body.nombre)))


@router.patch("/categorias/{categoria_id}", response_model=CategoriaOut)
async def renombrar(
    categoria_id: UUID,
    body: CategoriaIn,
    admin: Usuario = Depends(exigir("categoria.editar")),
    pool: asyncpg.Pool = Depends(get_pool),
) -> CategoriaOut:
    r = await categorias.renombrar(pool, admin.id, categoria_id, body.nombre)
    return CategoriaOut(**dict(r))


@router.delete("/categorias/{categoria_id}", status_code=204)
async def borrar(
    categoria_id: UUID,
    admin: Usuario = Depends(exigir("categoria.editar")),
    pool: asyncpg.Pool = Depends(get_pool),
) -> Response:
    await categorias.borrar(pool, admin.id, categoria_id)
    return Response(status_code=204)


@router.get("/categorias/{categoria_id}/productos", response_model=Pagina[ProductoDeCategoriaOut])
async def productos_de(
    categoria_id: UUID,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    _: Usuario = Depends(exigir("categoria.editar")),
    pool: asyncpg.Pool = Depends(get_pool),
) -> Pagina[ProductoDeCategoriaOut]:
    total, rows = await categorias.productos(pool, categoria_id, limit, offset)
    return Pagina(total=total, items=[ProductoDeCategoriaOut(**dict(r)) for r in rows])


@router.put("/productos/{producto_id}/categorias", response_model=list[CategoriaChicaOut])
async def asignar_a_producto(
    producto_id: UUID,
    body: CategoriasDeProductoIn,
    admin: Usuario = Depends(exigir("categoria.editar")),
    pool: asyncpg.Pool = Depends(get_pool),
) -> list[dict]:
    """Las categorías de un producto (reemplaza el conjunto; vacío = sin categorías)."""
    return await categorias.asignar_a_producto(pool, admin.id, producto_id, body.categoria_ids)
