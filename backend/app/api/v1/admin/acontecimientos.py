"""Acontecimientos del gráfico desde el panel: `/v1/admin/acontecimientos` (corte 23)."""

from datetime import date
from uuid import UUID

import asyncpg
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from app.auth import Usuario
from app.db import get_pool
from app.services import acontecimientos
from app.services.permisos import exigir

router = APIRouter(tags=["admin"])


class CategoriaRef(BaseModel):
    id: UUID
    nombre: str


class AcontecimientoOut(BaseModel):
    id: UUID
    fecha: date
    texto: str
    activo: bool
    categorias: list[CategoriaRef]


class AcontecimientoIn(BaseModel):
    fecha: date
    texto: str
    activo: bool = True
    categoria_ids: list[UUID] = Field(default_factory=list)


class AcontecimientoCambios(BaseModel):
    fecha: date | None = None
    texto: str | None = None
    activo: bool | None = None
    categoria_ids: list[UUID] | None = None  # si viene, reemplaza el conjunto; [] = global


@router.get("/acontecimientos", response_model=list[AcontecimientoOut])
async def listar(
    _: Usuario = Depends(exigir("acontecimiento.editar")), pool: asyncpg.Pool = Depends(get_pool)
) -> list[dict]:
    return await acontecimientos.listar(pool)


@router.post("/acontecimientos", response_model=AcontecimientoOut, status_code=201)
async def crear(
    body: AcontecimientoIn,
    admin: Usuario = Depends(exigir("acontecimiento.editar")),
    pool: asyncpg.Pool = Depends(get_pool),
) -> dict:
    return await acontecimientos.crear(
        pool, admin.id, body.fecha, body.texto, body.activo, body.categoria_ids
    )


@router.patch("/acontecimientos/{aid}", response_model=AcontecimientoOut)
async def editar(
    aid: UUID,
    body: AcontecimientoCambios,
    admin: Usuario = Depends(exigir("acontecimiento.editar")),
    pool: asyncpg.Pool = Depends(get_pool),
) -> dict:
    return await acontecimientos.editar(pool, admin.id, aid, body.model_dump(exclude_unset=True))


@router.delete("/acontecimientos/{aid}", status_code=204)
async def borrar(
    aid: UUID,
    admin: Usuario = Depends(exigir("acontecimiento.editar")),
    pool: asyncpg.Pool = Depends(get_pool),
) -> Response:
    await acontecimientos.borrar(pool, admin.id, aid)
    return Response(status_code=204)
