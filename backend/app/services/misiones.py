"""Misiones por refrescar (parte B, 0.2.x): qué pedirle a quien está en un local.

Las misiones se **calculan** al pedirlas (no son filas a cerrar): demanda desde `eventos`,
necesidad desde `precios` y tunables desde `config`. Lo único que se guarda es la reserva por
persona y sus respuestas (docs/superpowers/specs/2026-12-08-precios-por-refrescar-design.md).
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal
from uuid import UUID

import asyncpg

from app.services import config
from app.services.frescura import clasificar

Tipo = Literal["sin_precio", "refrescar"]


@dataclass(frozen=True)
class Candidata:
    producto_id: UUID
    ean: str
    nombre: str
    marca: str | None
    tipo: Tipo
    puntaje: float
    personas: int
    precio_actual: Decimal | None
    edad_dias: int | None
    karma: int  # lo que pagaría cumplirla (config)


_SQL_CANDIDATAS = """
with demanda as (
    select e.entidad_ref as ean, count(distinct e.usuario_id) as personas
    from eventos e join usuarios u on u.id = e.usuario_id
    where e.tipo = 'producto.escaneado'
      and e.entidad_ref is not null
      and e.datos->>'encontrado' = 'true'
      and e.ocurrio_en > now() - make_interval(days => $2)
      and u.karma >= $3
      and u.created_at <= now() - make_interval(days => $4)
    group by e.entidad_ref
    having count(distinct e.usuario_id) >= $5
), ultimo as (
    select distinct on (producto_canonico_id) producto_canonico_id, precio,
           (current_date - fecha::date) as edad_dias
    from precios
    where local_id = $1 and producto_canonico_id is not null
    order by producto_canonico_id, fecha desc
)
select pc.id, pc.ean, pc.nombre, pc.marca, d.personas, ul.precio, ul.edad_dias,
       coalesce((select max(c.prioridad_mision)
                 from productos_categorias pcat join categorias c on c.id = pcat.categoria_id
                 where pcat.producto_id = pc.id), 1) as prioridad
from demanda d
join productos_canonicos pc on pc.ean = d.ean and pc.estado_calidad is distinct from 'descartado'
left join ultimo ul on ul.producto_canonico_id = pc.id
where exists (select 1 from precios p where p.producto_canonico_id = pc.id)
"""


async def candidatas(
    conn: asyncpg.Connection, local_id: UUID | str, usuario_id: UUID | str
) -> list[Candidata]:
    """Todas las misiones posibles en el local, la de más puntaje primero. No aplica reservas
    ni descartes por persona (eso lo hace `obtener`)."""
    cfg = {
        k: await config.leer(conn, k)
        for k in (
            "mision_ventana_demanda_dias", "mision_min_personas", "mision_demanda_karma_min",
            "mision_demanda_cuenta_dias", "mision_peso_sin_precio", "mision_peso_rojo",
            "mision_peso_amarillo", "karma_mision_sin_precio", "karma_mision_refrescar",
            "umbral_verde_dias", "umbral_amarillo_dias",
        )
    }  # fmt: skip
    filas = await conn.fetch(
        _SQL_CANDIDATAS,
        UUID(str(local_id)),
        int(cfg["mision_ventana_demanda_dias"]),
        int(cfg["mision_demanda_karma_min"]),
        int(cfg["mision_demanda_cuenta_dias"]),
        int(cfg["mision_min_personas"]),
    )
    pesos = {
        "rojo": float(cfg["mision_peso_rojo"]),
        "amarillo": float(cfg["mision_peso_amarillo"]),
    }
    salida: list[Candidata] = []
    for f in filas:
        if f["edad_dias"] is None:
            tipo: Tipo = "sin_precio"
            peso = float(cfg["mision_peso_sin_precio"])
            karma = int(cfg["karma_mision_sin_precio"])
        else:
            color = clasificar(
                f["edad_dias"], int(cfg["umbral_verde_dias"]), int(cfg["umbral_amarillo_dias"])
            )
            if color == "verde":
                continue
            tipo, peso, karma = "refrescar", pesos[color], int(cfg["karma_mision_refrescar"])
        salida.append(
            Candidata(
                producto_id=f["id"],
                ean=f["ean"],
                nombre=f["nombre"],
                marca=f["marca"],
                tipo=tipo,
                puntaje=f["personas"] * peso * float(f["prioridad"]),
                personas=f["personas"],
                precio_actual=f["precio"],
                edad_dias=f["edad_dias"],
                karma=karma,
            )
        )
    # A igual puntaje, la de precio más viejo primero (sin precio = la más vieja).
    salida.sort(key=lambda c: (-c.puntaje, -(c.edad_dias if c.edad_dias is not None else 10**9)))
    return salida
