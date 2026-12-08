"""Misiones por refrescar (parte B, 0.2.x): qué pedirle a quien está en un local.

Las misiones se **calculan** al pedirlas (no son filas a cerrar): demanda desde `eventos`,
necesidad desde `precios` y tunables desde `config`. Lo único que se guarda es la reserva por
persona y sus respuestas (docs/superpowers/specs/2026-12-08-precios-por-refrescar-design.md).
"""

from dataclasses import dataclass
from datetime import datetime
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


class MisionNoEncontrada(Exception):
    """La misión no existe, venció o es de otra persona."""


@dataclass(frozen=True)
class Mision:
    id: UUID  # id de la reserva
    candidata: Candidata
    vence_en: datetime


async def obtener(conn: asyncpg.Connection, usuario_id: UUID, local_id: UUID) -> list[Mision]:
    """Las misiones de esta persona en el local: las que ya tenía reservadas (si siguen
    haciendo falta) y, hasta `mision_max_por_visita`, otras que nadie más tenga reservadas.

    El lock por local serializa el armado: dos personas a la vez no se llevan las mismas."""
    maximo = int(await config.leer(conn, "mision_max_por_visita"))
    horas = int(await config.leer(conn, "mision_reserva_horas"))
    dias_rechazo = int(await config.leer(conn, "mision_rechazo_dias"))
    min_ausencias = int(await config.leer(conn, "mision_ausencia_min_reportes"))
    dias_ausencia = int(await config.leer(conn, "mision_ausencia_dias"))
    async with conn.transaction():
        await conn.execute(
            "select pg_advisory_xact_lock(hashtextextended($1, 0))", f"misiones:{local_id}"
        )
        await conn.execute(
            "delete from mision_reservas where local_id = $1 and vence_en <= now()", local_id
        )
        cands = await candidatas(conn, local_id, usuario_id)
        por_clave = {(c.producto_id, c.tipo): c for c in cands}

        propias = await conn.fetch(
            "select id, producto_canonico_id, tipo, vence_en from mision_reservas "
            "where local_id = $1 and usuario_id = $2",
            local_id,
            usuario_id,
        )
        vigentes: dict[tuple[UUID, str], tuple[UUID, datetime]] = {}
        for r in propias:
            clave = (r["producto_canonico_id"], r["tipo"])
            if clave in por_clave:
                vigentes[clave] = (r["id"], r["vence_en"])
            else:  # el precio ya quedó fresco (o cambió de tipo): la misión se cayó
                await conn.execute("delete from mision_reservas where id = $1", r["id"])

        if len(vigentes) < maximo:
            ajenos = {
                r["producto_canonico_id"]
                for r in await conn.fetch(
                    "select producto_canonico_id from mision_reservas "
                    "where local_id = $1 and usuario_id <> $2",
                    local_id,
                    usuario_id,
                )
            }
            rechazados = {
                r["producto_canonico_id"]
                for r in await conn.fetch(
                    "select producto_canonico_id from mision_respuestas "
                    "where local_id = $1 and usuario_id = $2 and respuesta = 'rechazada' "
                    "and created_at > now() - make_interval(days => $3)",
                    local_id,
                    usuario_id,
                    dias_rechazo,
                )
            }
            ausentes = {
                r["producto_canonico_id"]
                for r in await conn.fetch(
                    "select producto_canonico_id from mision_respuestas "
                    "where local_id = $1 and respuesta = 'no_encontrado' "
                    "and created_at > now() - make_interval(days => $2) "
                    "group by producto_canonico_id having count(distinct usuario_id) >= $3",
                    local_id,
                    dias_ausencia,
                    min_ausencias,
                )
            }
            for c in cands:
                if len(vigentes) >= maximo:
                    break
                if (c.producto_id, c.tipo) in vigentes:
                    continue
                if c.producto_id in ajenos | rechazados | ausentes:
                    continue
                fila = await conn.fetchrow(
                    "insert into mision_reservas "
                    "(usuario_id, local_id, producto_canonico_id, tipo, vence_en) "
                    "values ($1, $2, $3, $4, now() + make_interval(hours => $5)) "
                    "on conflict (local_id, producto_canonico_id, tipo) do nothing "
                    "returning id, vence_en",
                    usuario_id,
                    local_id,
                    c.producto_id,
                    c.tipo,
                    horas,
                )
                if fila is not None:
                    vigentes[(c.producto_id, c.tipo)] = (fila["id"], fila["vence_en"])
    orden = {(c.producto_id, c.tipo): i for i, c in enumerate(cands)}
    return [
        Mision(id=rid, candidata=por_clave[clave], vence_en=vence)
        for clave, (rid, vence) in sorted(vigentes.items(), key=lambda kv: orden[kv[0]])
    ]


async def responder(
    conn: asyncpg.Connection,
    usuario_id: UUID,
    mision_id: UUID,
    respuesta: Literal["rechazada", "no_encontrado"],
) -> None:
    """«Ahora no» o «No lo encuentro»: se guarda (métrica y memoria) y se libera la reserva.
    No paga karma: la salida honesta no se premia."""
    async with conn.transaction():
        r = await conn.fetchrow(
            "delete from mision_reservas where id = $1 and usuario_id = $2 "
            "returning local_id, producto_canonico_id, tipo",
            mision_id,
            usuario_id,
        )
        if r is None:
            raise MisionNoEncontrada
        await conn.execute(
            "insert into mision_respuestas "
            "(usuario_id, local_id, producto_canonico_id, tipo, respuesta) "
            "values ($1, $2, $3, $4, $5)",
            usuario_id,
            r["local_id"],
            r["producto_canonico_id"],
            r["tipo"],
            respuesta,
        )


@dataclass(frozen=True)
class Reserva:
    id: UUID
    local_id: UUID
    producto_id: UUID
    tipo: str


async def buscar_reserva(
    conn: asyncpg.Connection, usuario_id: UUID, mision_id: UUID
) -> Reserva | None:
    """La reserva vigente de esta persona, o None (ajena, vencida o inexistente)."""
    r = await conn.fetchrow(
        "select id, local_id, producto_canonico_id, tipo from mision_reservas "
        "where id = $1 and usuario_id = $2 and vence_en > now() for update",
        mision_id,
        usuario_id,
    )
    if r is None:
        return None
    return Reserva(r["id"], r["local_id"], r["producto_canonico_id"], r["tipo"])


async def karma_de_cumplir(
    conn: asyncpg.Connection, usuario_id: UUID, tipo: str, *, sigue_igual: bool
) -> int:
    """Karma que paga cumplir la misión (sin contar `karma_por_carga`), recortado por lo que
    queda del tope diario `mision_karma_max_dia` (últimas 24 h)."""
    if sigue_igual:
        bruto = int(await config.leer(conn, "karma_sigue_igual"))
    elif tipo == "sin_precio":
        bruto = int(await config.leer(conn, "karma_mision_sin_precio"))
    else:
        bruto = int(await config.leer(conn, "karma_mision_refrescar"))
    tope = int(await config.leer(conn, "mision_karma_max_dia"))
    pagado = await conn.fetchval(
        "select coalesce(sum(karma), 0) from mision_respuestas "
        "where usuario_id = $1 and created_at > now() - interval '1 day'",
        usuario_id,
    )
    return max(0, min(bruto, tope - int(pagado)))


async def cumplir(conn: asyncpg.Connection, usuario_id: UUID, reserva: Reserva, karma: int) -> None:
    """La misión se cumplió: se libera la reserva y se anota lo que pagó."""
    await conn.execute("delete from mision_reservas where id = $1", reserva.id)
    await conn.execute(
        "insert into mision_respuestas "
        "(usuario_id, local_id, producto_canonico_id, tipo, respuesta, karma) "
        "values ($1, $2, $3, $4, 'cumplida', $5)",
        usuario_id,
        reserva.local_id,
        reserva.producto_id,
        reserva.tipo,
        karma,
    )
