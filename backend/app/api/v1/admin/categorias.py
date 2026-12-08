"""Categorías (rubros) desde el panel: `/v1/admin/categorias` (corte 23)."""

from typing import Literal
from uuid import UUID

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field

from app.api.v1.admin.filtros_catalogo import FiltrosProductos, construir
from app.api.v1.admin.paginas import Pagina
from app.auth import Usuario
from app.db import get_pool
from app.services import categorias, clasificacion
from app.services.permisos import exigir

router = APIRouter(tags=["admin"])


class CategoriaOut(BaseModel):
    id: UUID
    nombre: str
    productos: int
    acontecimientos: int
    prioridad_mision: float = 1.0


class CategoriaChicaOut(BaseModel):
    id: UUID
    nombre: str


class CategoriasDeProductoIn(BaseModel):
    categoria_ids: list[UUID]


class CategoriaIn(BaseModel):
    nombre: str


class CategoriaPatch(BaseModel):
    nombre: str | None = None
    # Multiplicador del puntaje de las misiones (1 = normal; 2 = el doble de prioridad).
    prioridad_mision: float | None = Field(default=None, gt=0, le=100)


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
    body: CategoriaPatch,
    admin: Usuario = Depends(exigir("categoria.editar")),
    pool: asyncpg.Pool = Depends(get_pool),
) -> CategoriaOut:
    """Renombra y/o cambia la prioridad para misiones. Solo cambia lo que viene."""
    if body.nombre is None and body.prioridad_mision is None:
        raise HTTPException(422, "no hay nada para cambiar")
    r = None
    if body.nombre is not None:
        r = await categorias.renombrar(pool, admin.id, categoria_id, body.nombre)
    if body.prioridad_mision is not None:
        r = await categorias.cambiar_prioridad(pool, admin.id, categoria_id, body.prioridad_mision)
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


class MasaIn(BaseModel):
    """Qué productos: una lista de EANs (`eans`) o los resultados de un filtro (`query`)."""

    modo: Literal["eans", "query"]
    eans: list[str] = Field(default_factory=list)
    filtros: FiltrosProductos = Field(default_factory=FiltrosProductos)
    excluir_eans: list[str] = Field(default_factory=list)


class MasaOut(BaseModel):
    encontrados: int  # productos que cumplen lo pedido
    afectados: int  # a los que de verdad se les agregó / quitó la categoría
    sin_cambio: int  # ya la tenían (asignar) o no la tenían (quitar)
    no_encontrados: list[str]  # EAN que no existen (solo modo `eans`)


async def _masa(
    categoria_id: UUID, body: MasaIn, admin: Usuario, pool: asyncpg.Pool, quitar: bool
) -> MasaOut:
    if body.modo == "eans":
        r = await clasificacion.por_eans(pool, admin.id, categoria_id, body.eans, quitar)
    else:
        c = construir(body.filtros)
        r = await clasificacion.por_filtro(
            pool, admin.id, categoria_id, c.condiciones, c.args, body.excluir_eans, quitar,
            body.filtros.model_dump(mode="json", exclude_defaults=True),
        )  # fmt: skip
    return MasaOut(**r)


@router.post("/categorias/{categoria_id}/asignar", response_model=MasaOut)
async def asignar_en_masa(
    categoria_id: UUID,
    body: MasaIn,
    admin: Usuario = Depends(exigir("categoria.editar")),
    pool: asyncpg.Pool = Depends(get_pool),
) -> MasaOut:
    """Agrega la categoría a muchos productos (aditivo e idempotente; los descartados entran)."""
    return await _masa(categoria_id, body, admin, pool, quitar=False)


@router.post("/categorias/{categoria_id}/quitar", response_model=MasaOut)
async def quitar_en_masa(
    categoria_id: UUID,
    body: MasaIn,
    admin: Usuario = Depends(exigir("categoria.editar")),
    pool: asyncpg.Pool = Depends(get_pool),
) -> MasaOut:
    """Saca la categoría de muchos productos (las otras categorías no se tocan)."""
    return await _masa(categoria_id, body, admin, pool, quitar=True)
