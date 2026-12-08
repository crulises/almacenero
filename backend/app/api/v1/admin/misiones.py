"""Tablero de misiones en el panel: `/v1/admin/misiones/resumen` (parte B)."""

from uuid import UUID

import asyncpg
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.auth import Usuario
from app.db import get_pool
from app.services.permisos import exigir

router = APIRouter(prefix="/misiones", tags=["misiones"])


class LocalResumen(BaseModel):
    local_id: UUID
    nombre: str
    cumplidas: int
    rechazadas: int
    no_encontrado: int


class Resumen(BaseModel):
    dias: int
    mostradas: int  # veces que la app mostró misiones (evento `mision.mostrada`)
    abiertas: int  # veces que se abrió la pestaña (evento `mision.abierta`)
    cumplidas: int
    rechazadas: int
    no_encontrado: int
    por_local: list[LocalResumen]


@router.get("/resumen", response_model=Resumen)
async def resumen(
    dias: int = Query(30, ge=1, le=365),
    _: Usuario = Depends(exigir("dashboard.ver")),
    pool: asyncpg.Pool = Depends(get_pool),
) -> Resumen:
    """Qué pasó con las misiones en los últimos `dias`: lo que se mostró y lo que la gente hizo."""
    ev = await pool.fetch(
        "select tipo, count(*) n from eventos where tipo in ('mision.mostrada', 'mision.abierta') "
        "and ocurrio_en > now() - make_interval(days => $1) group by tipo",
        dias,
    )
    ev = {r["tipo"]: r["n"] for r in ev}
    por_local = await pool.fetch(
        """
        select r.local_id, l.nombre,
               count(*) filter (where r.respuesta = 'cumplida') as cumplidas,
               count(*) filter (where r.respuesta = 'rechazada') as rechazadas,
               count(*) filter (where r.respuesta = 'no_encontrado') as no_encontrado
        from mision_respuestas r join locales l on l.id = r.local_id
        where r.created_at > now() - make_interval(days => $1)
        group by r.local_id, l.nombre
        order by count(*) desc, l.nombre
        limit 50
        """,
        dias,
    )
    total = await pool.fetchrow(
        """
        select count(*) filter (where respuesta = 'cumplida') as cumplidas,
               count(*) filter (where respuesta = 'rechazada') as rechazadas,
               count(*) filter (where respuesta = 'no_encontrado') as no_encontrado
        from mision_respuestas where created_at > now() - make_interval(days => $1)
        """,
        dias,
    )
    return Resumen(
        dias=dias,
        mostradas=ev.get("mision.mostrada", 0),
        abiertas=ev.get("mision.abierta", 0),
        cumplidas=total["cumplidas"],
        rechazadas=total["rechazadas"],
        no_encontrado=total["no_encontrado"],
        por_local=[LocalResumen(**dict(r)) for r in por_local],
    )
