"""Misiones por refrescar: `/v1/misiones` (parte B, 0.2.x)."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel

from app.auth import Usuario
from app.db import get_pool
from app.services import config, misiones
from app.services.permisos import exigir
from app.services.ratelimit import limitar

router = APIRouter(tags=["misiones"])

Estado = Literal["ok", "sin_ubicacion_precisa", "fuera_de_local", "local_no_habilitado"]


class LocalChico(BaseModel):
    id: UUID
    nombre: str


class MisionOut(BaseModel):
    id: UUID
    ean: str
    nombre: str
    marca: str | None
    tipo: Literal["sin_precio", "refrescar"]
    motivo: str
    karma: int
    precio_actual: Decimal | None
    edad_dias: int | None
    vence_en: datetime


class MisionesOut(BaseModel):
    estado: Estado
    mensaje: str
    local: LocalChico | None = None
    cantidad: int = 0
    misiones: list[MisionOut] = []


class RespuestaIn(BaseModel):
    respuesta: Literal["rechazada", "no_encontrado"]


def _motivo(c: misiones.Candidata) -> str:
    if c.tipo == "sin_precio":
        return "Nadie lo cargó acá todavía"
    dias = c.edad_dias or 0
    return "Precio de hoy" if dias == 0 else f"Precio de hace {dias} días"


def _mision_out(x: misiones.Mision) -> MisionOut:
    c = x.candidata
    return MisionOut(
        id=x.id,
        ean=c.ean,
        nombre=c.nombre,
        marca=c.marca,
        tipo=c.tipo,
        motivo=_motivo(c),
        karma=c.karma,
        precio_actual=c.precio_actual,
        edad_dias=c.edad_dias,
        vence_en=x.vence_en,
    )


@router.get("/misiones", response_model=MisionesOut)
async def pedir_misiones(
    lat: float = Query(ge=-90, le=90),
    lng: float = Query(ge=-180, le=180),
    precision_m: float | None = Query(default=None, ge=0),
    user: Usuario = Depends(exigir("precio.cargar")),
    pool: asyncpg.Pool = Depends(get_pool),
) -> MisionesOut:
    """Las misiones de quien está en un local: calcula, reserva y devuelve. Nunca da 403 por
    ubicación: si no se puede, dice por qué (`estado`) para que la app lo explique."""
    limitar(f"misiones:{user.id}", 60, 3600, "pediste misiones demasiadas veces: probá más tarde")
    radio = float(await config.leer(pool, "geofence_metros"))
    precision_max = float(await config.leer(pool, "geofence_precision_max_m"))
    if precision_m is not None and precision_m > precision_max:
        return MisionesOut(
            estado="sin_ubicacion_precisa",
            mensaje="La ubicación es muy imprecisa: esperá a que mejore el GPS.",
        )
    # Gana el habilitado más cercano; sin ninguno, el verificado más cercano (para explicarlo).
    local = await pool.fetchrow(
        """
        select l.id, l.nombre, l.misiones_habilitadas
        from locales l
        where l.fusionado_en is null and l.verificado
          and st_dwithin(l.ubicacion, st_makepoint($2::float8, $1::float8)::geography, $3)
        order by l.misiones_habilitadas desc,
                 st_distance(l.ubicacion, st_makepoint($2::float8, $1::float8)::geography)
        limit 1
        """,
        lat,
        lng,
        radio,
    )
    if local is None:
        return MisionesOut(
            estado="fuera_de_local",
            mensaje="Acercate a un supermercado o despensa para ver misiones.",
        )
    chico = LocalChico(id=local["id"], nombre=local["nombre"])
    if not local["misiones_habilitadas"]:
        return MisionesOut(
            estado="local_no_habilitado",
            mensaje="Este local todavía no tiene misiones.",
            local=chico,
        )
    async with pool.acquire() as conn:
        hechas = await misiones.obtener(conn, user.id, local["id"])
    return MisionesOut(
        estado="ok",
        mensaje="" if hechas else "Por ahora no hay nada para refrescar acá.",
        local=chico,
        cantidad=len(hechas),
        misiones=[_mision_out(x) for x in hechas],
    )


@router.post("/misiones/{mision_id}/responder", status_code=204)
async def responder_mision(
    mision_id: UUID,
    body: RespuestaIn,
    user: Usuario = Depends(exigir("precio.cargar")),
    pool: asyncpg.Pool = Depends(get_pool),
) -> Response:
    """«Ahora no» o «No lo encuentro». No suma karma."""
    async with pool.acquire() as conn:
        try:
            await misiones.responder(conn, user.id, mision_id, body.respuesta)
        except misiones.MisionNoEncontrada:
            raise HTTPException(404, "esa misión no existe o ya no es tuya") from None
    return Response(status_code=204)
