"""Parámetros del normalizador desde el panel: `/v1/admin/parametros` (corte 26)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

import asyncpg
from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel

from app.api.v1.admin.paginas import Pagina
from app.auth import Usuario
from app.db import get_pool
from app.services import parametros as svc
from app.services.permisos import exigir

router = APIRouter(prefix="/parametros", tags=["admin"])
_editar = exigir("parametros.editar")


class EstadoOut(BaseModel):
    modificado_en: datetime | None
    aplicado_en: datetime | None
    pendiente: bool


@router.get("/estado", response_model=EstadoOut)
async def estado(_: Usuario = Depends(_editar), pool: asyncpg.Pool = Depends(get_pool)):
    return await svc.estado(pool)


# ------------------------------------------------------------------- envases
class CodigoOut(BaseModel):
    id: UUID
    codigo: str
    en_nombre: int


class TipoEnvaseOut(BaseModel):
    id: UUID
    nombre: str
    productos: int
    codigos: list[CodigoOut]


class TipoIn(BaseModel):
    nombre: str


class TipoOut(BaseModel):
    id: UUID
    nombre: str


class CodigoIn(BaseModel):
    codigo: str
    en_nombre: Literal[0, 1, 2] = 0
    tipo_envase_id: UUID | None = None  # en el alta lo da la ruta; al editar permite moverlo


@router.get("/envases", response_model=list[TipoEnvaseOut])
async def listar_envases(_: Usuario = Depends(_editar), pool: asyncpg.Pool = Depends(get_pool)):
    return await svc.listar_envases(pool)


@router.post("/envases", response_model=TipoEnvaseOut, status_code=201)
async def crear_tipo(
    body: TipoIn, admin: Usuario = Depends(_editar), pool: asyncpg.Pool = Depends(get_pool)
):
    r = await svc.crear_tipo(pool, admin.id, body.nombre)
    return {"id": r["id"], "nombre": r["nombre"], "productos": 0, "codigos": []}


@router.put("/envases/codigos/{codigo_id}", response_model=CodigoOut)
async def editar_codigo(
    codigo_id: UUID,
    body: CodigoIn,
    admin: Usuario = Depends(_editar),
    pool: asyncpg.Pool = Depends(get_pool),
):
    tipo = body.tipo_envase_id or await pool.fetchval(
        "select tipo_envase_id from envases_codigos where id = $1", codigo_id
    )
    return await svc.editar_codigo(pool, admin.id, codigo_id, tipo, body.codigo, body.en_nombre)


@router.delete("/envases/codigos/{codigo_id}", status_code=204)
async def borrar_codigo(
    codigo_id: UUID, admin: Usuario = Depends(_editar), pool: asyncpg.Pool = Depends(get_pool)
):
    await svc.borrar_codigo(pool, admin.id, codigo_id)
    return Response(status_code=204)


@router.put("/envases/{tipo_id}", response_model=TipoOut)
async def editar_tipo(
    tipo_id: UUID,
    body: TipoIn,
    admin: Usuario = Depends(_editar),
    pool: asyncpg.Pool = Depends(get_pool),
):
    return await svc.editar_tipo(pool, admin.id, tipo_id, body.nombre)


@router.delete("/envases/{tipo_id}", status_code=204)
async def borrar_tipo(
    tipo_id: UUID, admin: Usuario = Depends(_editar), pool: asyncpg.Pool = Depends(get_pool)
):
    await svc.borrar_tipo(pool, admin.id, tipo_id)
    return Response(status_code=204)


@router.post("/envases/{tipo_id}/codigos", response_model=CodigoOut, status_code=201)
async def crear_codigo(
    tipo_id: UUID,
    body: CodigoIn,
    admin: Usuario = Depends(_editar),
    pool: asyncpg.Pool = Depends(get_pool),
):
    return await svc.crear_codigo(pool, admin.id, tipo_id, body.codigo, body.en_nombre)


# -------------------------------------------------------------------- marcas
class MarcaOut(BaseModel):
    id: UUID
    alias: str
    marca: str


class MarcaIn(BaseModel):
    alias: str
    marca: str


@router.get("/marcas", response_model=Pagina[MarcaOut])
async def listar_marcas(
    q: str | None = Query(None, max_length=80),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    _: Usuario = Depends(_editar),
    pool: asyncpg.Pool = Depends(get_pool),
):
    total, rows = await svc.listar_marcas(pool, q, limit, offset)
    return Pagina(total=total, items=[dict(r) for r in rows])


@router.post("/marcas", response_model=MarcaOut, status_code=201)
async def crear_marca(
    body: MarcaIn, admin: Usuario = Depends(_editar), pool: asyncpg.Pool = Depends(get_pool)
):
    return await svc.crear_marca(pool, admin.id, body.alias, body.marca)


@router.put("/marcas/{marca_id}", response_model=MarcaOut)
async def editar_marca(
    marca_id: UUID,
    body: MarcaIn,
    admin: Usuario = Depends(_editar),
    pool: asyncpg.Pool = Depends(get_pool),
):
    return await svc.editar_marca(pool, admin.id, marca_id, body.alias, body.marca)


@router.delete("/marcas/{marca_id}", status_code=204)
async def borrar_marca(
    marca_id: UUID, admin: Usuario = Depends(_editar), pool: asyncpg.Pool = Depends(get_pool)
):
    await svc.borrar_marca(pool, admin.id, marca_id)
    return Response(status_code=204)


class PrioritariaOut(BaseModel):
    id: UUID
    marca: str


class PrioritariaIn(BaseModel):
    marca: str


@router.get("/marcas-prioritarias", response_model=list[PrioritariaOut])
async def listar_prioritarias(
    _: Usuario = Depends(_editar), pool: asyncpg.Pool = Depends(get_pool)
):
    return [dict(r) for r in await svc.listar_prioritarias(pool)]


@router.post("/marcas-prioritarias", response_model=PrioritariaOut, status_code=201)
async def crear_prioritaria(
    body: PrioritariaIn, admin: Usuario = Depends(_editar), pool: asyncpg.Pool = Depends(get_pool)
):
    return await svc.crear_prioritaria(pool, admin.id, body.marca)


@router.delete("/marcas-prioritarias/{id_}", status_code=204)
async def borrar_prioritaria(
    id_: UUID, admin: Usuario = Depends(_editar), pool: asyncpg.Pool = Depends(get_pool)
):
    await svc.borrar_prioritaria(pool, admin.id, id_)
    return Response(status_code=204)


# -------------------------------------------------------------- abreviaturas
class AbreviaturaOut(BaseModel):
    id: UUID
    token: str
    expansion: str | None
    contexto: str | None
    ambigua: bool


class AbreviaturaIn(BaseModel):
    token: str
    expansion: str | None = None
    contexto: str | None = None
    ambigua: bool = False


@router.get("/abreviaturas", response_model=list[AbreviaturaOut])
async def listar_abreviaturas(
    q: str | None = Query(None, max_length=80),
    tipo: Literal["inequivoca", "contexto", "ambigua"] | None = None,
    _: Usuario = Depends(_editar),
    pool: asyncpg.Pool = Depends(get_pool),
):
    return [dict(r) for r in await svc.listar_abreviaturas(pool, q, tipo)]


@router.post("/abreviaturas", response_model=AbreviaturaOut, status_code=201)
async def crear_abreviatura(
    body: AbreviaturaIn, admin: Usuario = Depends(_editar), pool: asyncpg.Pool = Depends(get_pool)
):
    return await svc.crear_abreviatura(
        pool, admin.id, body.token, body.expansion, body.contexto, body.ambigua
    )


@router.put("/abreviaturas/{id_}", response_model=AbreviaturaOut)
async def editar_abreviatura(
    id_: UUID,
    body: AbreviaturaIn,
    admin: Usuario = Depends(_editar),
    pool: asyncpg.Pool = Depends(get_pool),
):
    return await svc.editar_abreviatura(
        pool, admin.id, id_, body.token, body.expansion, body.contexto, body.ambigua
    )


@router.delete("/abreviaturas/{id_}", status_code=204)
async def borrar_abreviatura(
    id_: UUID, admin: Usuario = Depends(_editar), pool: asyncpg.Pool = Depends(get_pool)
):
    await svc.borrar_abreviatura(pool, admin.id, id_)
    return Response(status_code=204)
