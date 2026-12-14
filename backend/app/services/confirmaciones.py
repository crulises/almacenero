"""Cuánto respaldo tiene el precio vigente de un producto en un local (parte C, primer corte).

El **valor vigente** es la racha de cargas seguidas más recientes con el mismo precio. Lo respaldan
quienes lo cargaron en la racha y quienes votaron «ok» sobre alguna de esas cargas, sin contar a
quien la abrió, ni a cuentas restringidas, ni a las del mismo dispositivo que quien la abrió.
Se calcula al pedirlo: no hay contadores guardados.
"""

from uuid import UUID

import asyncpg

from app.services import config, moderacion
from app.services.karma import sumar_karma

# `$1` producto, `$2` locales, `$3` quien mira, `$4` umbral de restricción por karma.
_ESTADO = """
with filas as (
    select p.id, p.local_id, p.precio, p.user_id,
           current_date - p.fecha::date as edad_dias,
           row_number() over w as n,
           first_value(p.precio) over w as vigente
    from precios p
    where p.producto_canonico_id = $1 and p.local_id = any($2::uuid[])
    window w as (partition by p.local_id order by p.fecha desc, p.created_at desc, p.id desc)
),
racha as (
    select f.* from filas f
    where not exists (
        select 1 from filas g
        where g.local_id = f.local_id and g.n <= f.n and g.precio <> g.vigente
    )
),
cabeza as (
    select local_id,
           (array_agg(id order by n))[1] as precio_id,
           (array_agg(precio order by n))[1] as precio,
           (array_agg(edad_dias order by n))[1] as edad_dias,
           (array_agg(user_id order by n desc))[1] as abrio
    from racha group by local_id
),
votos as (
    select r.local_id, v.user_id from racha r
    join validaciones v on v.precio_id = r.id and v.resultado = 'ok'
),
respaldo as (
    select local_id, user_id, false as voto from racha
    union all
    select local_id, user_id, true from votos
),
cuentan as (
    select s.local_id, s.user_id, bool_or(s.voto) as voto
    from respaldo s
    join cabeza c on c.local_id = s.local_id
    join usuarios u on u.id = s.user_id
    where s.user_id <> c.abrio and u.estado = 'activo' and u.karma > $4
      and not exists (
          select 1 from usuarios o
          join dispositivos d1 on d1.auth_id = o.auth_id
          join dispositivos d2 on d2.hash = d1.hash
          where o.id = c.abrio and d2.auth_id = u.auth_id
      )
    group by s.local_id, s.user_id
)
select c.local_id, c.precio_id, c.precio, c.edad_dias, c.abrio,
       count(k.user_id) as confirmaciones,
       count(k.user_id) filter (where k.voto) as votos,
       exists (
           select 1 from racha r where r.local_id = c.local_id and r.user_id = $3
       ) as es_mio,
       exists (
           select 1 from votos v where v.local_id = c.local_id and v.user_id = $3
       ) as ya_voto
from cabeza c left join cuentan k on k.local_id = c.local_id
group by c.local_id, c.precio_id, c.precio, c.edad_dias, c.abrio
"""


async def por_local(
    conn: asyncpg.Connection | asyncpg.Pool,
    producto_id: UUID,
    locales: list[UUID],
    usuario_id: UUID,
) -> dict[UUID, asyncpg.Record]:
    _, restriccion = await moderacion.umbrales(conn)
    filas = await conn.fetch(_ESTADO, producto_id, locales, usuario_id, restriccion)
    return {f["local_id"]: f for f in filas}


async def estado(
    conn: asyncpg.Connection, producto_id: UUID, local_id: UUID, usuario_id: UUID
) -> asyncpg.Record | None:
    return (await por_local(conn, producto_id, [local_id], usuario_id)).get(local_id)


async def bloquear_usuarios(conn: asyncpg.Connection, *ids: UUID | None) -> None:
    """Toma las filas en orden de id: quien vota puede pagarle karma a otra cuenta, y dos personas
    confirmándose a la vez se trabarían si cada una bloqueara primero la suya."""
    await conn.fetch(
        "select 1 from usuarios where id = any($1::uuid[]) order by id for update",
        [i for i in ids if i is not None],
    )


async def anotar(
    conn: asyncpg.Connection,
    producto_id: UUID,
    local_id: UUID,
    votante: UUID,
    resultado: str,
) -> bool:
    """Vota sobre el precio vigente (dentro de una transacción). Devuelve si el voto «ok» cuenta
    como respaldo; con el primero que cuenta, cobra quien abrió la racha."""
    antes = await estado(conn, producto_id, local_id, votante)
    if antes is None or antes["es_mio"]:
        return False
    # El bono de quien cargó sale del tope diario de quien vota (si no, se farmea de a dos).
    bono = await karma_de_confirmar(conn, votante, "karma_confirmado")
    await conn.execute(
        "insert into validaciones (precio_id, user_id, resultado) values ($1, $2, $3) "
        "on conflict do nothing",
        antes["precio_id"],
        votante,
        resultado,
    )
    if resultado != "ok":
        return False
    despues = await estado(conn, producto_id, local_id, votante)
    cuenta = despues["votos"] > antes["votos"]
    if cuenta and antes["votos"] == 0:
        await sumar_karma(conn, antes["abrio"], bono)
    return cuenta


async def karma_de_confirmar(conn: asyncpg.Connection, usuario_id: UUID, clave: str) -> int:
    """Lo que se le paga a quien confirma, con el tope diario. Llamar ANTES de anotar el voto.

    shortcut: el tope cuenta los votos «ok» de 24 h por `karma_validar` (no hay columna de karma en
    `validaciones`); si algún día paga montos distintos, guardar el karma pagado.
    """
    previos = await conn.fetchval(
        "select count(*) from validaciones where user_id = $1 and resultado = 'ok' "
        "and created_at > now() - interval '1 day'",
        usuario_id,
    )
    tope = int(await config.leer(conn, "validacion_karma_max_dia"))
    usado = previos * int(await config.leer(conn, "karma_validar"))
    return max(0, min(int(await config.leer(conn, clave)), tope - usado))
