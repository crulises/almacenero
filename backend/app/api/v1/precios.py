from decimal import Decimal
from uuid import UUID

import asyncpg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator

from app.api.v1.productos import es_ean_de_balanza
from app.auth import CUENTA_FUSIONADA, Usuario
from app.db import get_pool
from app.services import config, confirmaciones, desvio, misiones
from app.services.karma import karma_por_carga, sumar_karma
from app.services.permisos import exigir

router = APIRouter(tags=["precios"])


class PrecioIn(BaseModel):
    ean: str
    local_id: UUID
    # Con `sigue_igual` no se manda: el servidor repite el último precio del producto en el local.
    precio: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    sigue_igual: bool = False
    # Misión que se cumple con esta carga (parte B); si no es de esta persona no da bonus.
    mision_id: UUID | None = None
    # El «No» de la ficha: el precio que la persona vio mal y está reemplazando.
    corrige_precio_id: UUID | None = None
    # La persona ya vio el aviso por desvío y quiere guardarlo igual.
    confirmar_desvio: bool = False
    # Dónde está el usuario al cargar (geofence, Doc 1): el celular la informa.
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    precision_m: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _precio_o_sigue_igual(self) -> "PrecioIn":
        if self.sigue_igual == (self.precio is not None):
            raise ValueError("mandá `precio`, o `sigue_igual` sin precio (una cosa o la otra)")
        if self.sigue_igual and self.corrige_precio_id is not None:
            raise ValueError("`corrige_precio_id` va con `precio`, no con `sigue_igual`")
        return self


PRECIO_CAMBIO = {
    "codigo": "precio_cambio",
    "mensaje": "ese precio ya cambió: mirá el nuevo antes de responder",
}


class PrecioCreado(BaseModel):
    precio_id: UUID
    karma: int  # karma del usuario ya actualizado
    karma_sumado: int  # 0 si repetía un precio ya cargado por el mismo usuario
    primer_precio: bool = False  # fue el primer precio del producto en cualquier local (bonus)
    mision_cumplida: bool = False  # la carga cumplió una misión (el bonus va en `karma_sumado`)


async def _exigir_cerca(
    conn: asyncpg.Connection, distancia_m: float, precision_m: float | None
) -> None:
    """Geofence: solo se carga estando cerca del local (Doc 1, «Ubicación»).

    Un GPS impreciso no se rechaza a ciegas: se pide reintentar. La ubicación la
    informa el celular, así que esto frena el ruido, no a quien la simule.
    """
    radio = float(await config.leer(conn, "geofence_metros"))
    precision_max = float(await config.leer(conn, "geofence_precision_max_m"))
    if precision_m is not None and precision_m > precision_max:
        raise HTTPException(
            403,
            detail={
                "codigo": "precision_baja",
                "mensaje": "la ubicación es muy imprecisa: esperá a que mejore el GPS",
                "precision_m": round(precision_m),
                "precision_max_m": round(precision_max),
            },
        )
    if distancia_m > radio:
        raise HTTPException(
            403,
            detail={
                "codigo": "fuera_de_rango",
                "mensaje": f"estás a {round(distancia_m)} m del local",
                "distancia_m": round(distancia_m),
                "radio_m": round(radio),
            },
        )


async def _exigir_bajo_limite(conn: asyncpg.Connection, user_id: UUID) -> None:
    """Tope de cargas por usuario por hora y por día (`config`). Frena a quien
    automatiza; el uso normal (cargar en el súper) queda muy lejos."""
    for clave, ventana, texto in (
        ("max_precios_por_hora", "1 hour", "esta hora"),
        ("max_precios_por_dia", "1 day", "hoy"),
    ):
        maximo = int(await config.leer(conn, clave))
        cargados = await conn.fetchval(
            f"select count(*) from precios where user_id = $1 "
            f"and created_at > now() - interval '{ventana}'",
            user_id,
        )
        if cargados >= maximo:
            raise HTTPException(
                429,
                detail={
                    "codigo": "limite_cargas",
                    "mensaje": f"llegaste al máximo de precios cargados {texto}",
                },
            )


@router.post("/precios", response_model=PrecioCreado, status_code=201)
async def cargar_precio(
    body: PrecioIn,
    user: Usuario = Depends(exigir("precio.cargar")),
    pool: asyncpg.Pool = Depends(get_pool),
) -> PrecioCreado:
    if es_ean_de_balanza(body.ean):
        raise HTTPException(422, "EAN de balanza: productos genéricos no habilitados")

    async with pool.acquire() as conn, conn.transaction():
        # Serializa las cargas del mismo usuario: dos requests a la vez no se cuelan
        # por debajo del tope.
        votando = body.sigue_igual or body.corrige_precio_id is not None
        abrio = None
        if votando:
            producto = await conn.fetchval(
                "select id from productos_canonicos where ean = $1", body.ean
            )
            previo = await confirmaciones.estado(conn, producto, body.local_id, user.id)
            abrio = previo and previo["abrio"]
        await confirmaciones.bloquear_usuarios(conn, user.id, abrio)
        estado = await conn.fetchval("select estado from usuarios where id = $1", user.id)
        if estado == "fusionada":
            # Un reclamo del admin pasó entre `current_user` y este lock: la cuenta ya no se usa.
            raise HTTPException(status_code=403, detail=CUENTA_FUSIONADA)
        await _exigir_bajo_limite(conn, user.id)
        producto_id = await conn.fetchval(
            "select id from productos_canonicos "
            "where ean = $1 and estado_calidad is distinct from 'descartado'",
            body.ean,
        )
        if producto_id is None:
            raise HTTPException(404, "producto no encontrado en el catálogo")
        distancia = await conn.fetchval(
            """
            select st_distance(ubicacion, st_makepoint($2::float8, $3::float8)::geography)
            from locales where id = $1 and fusionado_en is null
            """,
            body.local_id,
            body.lng,
            body.lat,
        )
        if distancia is None:
            raise HTTPException(404, "local no encontrado")
        await _exigir_cerca(conn, distancia, body.precision_m)

        valor = body.precio
        if body.sigue_igual:
            # «Sigue igual»: se repite el último precio del producto en este local.
            valor = await conn.fetchval(
                "select precio from precios where producto_canonico_id = $1 and local_id = $2 "
                "order by fecha desc, created_at desc, id desc limit 1",
                producto_id,
                body.local_id,
            )
            if valor is None:
                raise HTTPException(
                    422,
                    detail={
                        "codigo": "sin_precio_vigente",
                        "mensaje": "este local no tiene un precio de este producto para repetir",
                    },
                )
            # Solo se renueva lo que ya envejeció: sobre un precio fresco no hay nada que confirmar
            # (y sería una forma de sumar karma sin aportar nada).
            edad = await conn.fetchval(
                "select current_date - max(fecha)::date from precios "
                "where producto_canonico_id = $1 and local_id = $2",
                producto_id,
                body.local_id,
            )
            if edad <= int(await config.leer(conn, "umbral_verde_dias")):
                raise HTTPException(
                    422,
                    detail={
                        "codigo": "ya_esta_fresco",
                        "mensaje": "ese precio es reciente: todavía no hace falta renovarlo",
                    },
                )

        # Repetir el mismo precio en el mismo local dentro de la ventana de frescura
        # no suma karma (corta el farmeo). El precio se guarda igual: confirma que
        # sigue vigente.
        repetido = await conn.fetchval(
            """
            select exists (
                select 1 from precios
                where user_id = $1 and producto_canonico_id = $2 and local_id = $3
                  and precio = $4 and created_at > now() - make_interval(days => $5)
            )
            """,
            user.id,
            producto_id,
            body.local_id,
            valor,
            int(await config.leer(conn, "ventana_frescura_dias")),
        )

        # Bonus por ser el primero en cargar el producto: una sola vez. El lock por producto
        # evita que dos cargas simultáneas cobren las dos el bonus.
        await conn.execute("select pg_advisory_xact_lock(hashtextextended($1, 0))", body.ean)
        primero = not await conn.fetchval(
            "select exists (select 1 from precios where producto_canonico_id = $1)", producto_id
        )

        if not body.sigue_igual and not body.confirmar_desvio:
            anterior = await desvio.ultimo_si_se_desvia(conn, producto_id, body.local_id, valor)
            if anterior is not None:
                raise HTTPException(
                    422,
                    detail={
                        "codigo": "precio_desviado",
                        "mensaje": "ese precio se aleja mucho del último cargado en este local",
                        "anterior": str(anterior),
                    },
                )

        # Voto sobre el precio previo: repetirlo lo confirma; otro valor lo desmiente.
        if votando:
            previo = await confirmaciones.estado(conn, producto_id, body.local_id, user.id)
            if body.corrige_precio_id is not None and (
                previo is None or previo["precio_id"] != body.corrige_precio_id
            ):
                raise HTTPException(409, detail=PRECIO_CAMBIO)
            if previo is not None:
                resultado = "ok" if previo["precio"] == valor else "mal"
                await confirmaciones.anotar(conn, producto_id, body.local_id, user.id, resultado)

        precio_id = await conn.fetchval(
            """
            insert into precios (producto_canonico_id, local_id, precio, user_id)
            values ($1, $2, $3, $4) returning id
            """,
            producto_id,
            body.local_id,
            valor,
            user.id,
        )
        if body.sigue_igual:
            # Es un toque, no una carga: solo `karma_sigue_igual` (y nada si repite lo propio).
            sumado = 0 if repetido else int(await config.leer(conn, "karma_sigue_igual"))
        else:
            sumado = 0 if repetido else karma_por_carga()
            if primero:
                sumado += int(await config.leer(conn, "karma_primer_precio"))

        cumplida = False
        if body.mision_id is not None:
            reserva = await misiones.buscar_reserva(conn, user.id, body.mision_id)
            if (
                reserva is not None
                and reserva.local_id == body.local_id
                and reserva.producto_id == producto_id
                and not (reserva.tipo == "sin_precio" and body.sigue_igual)
            ):
                pagado = 0
                if not repetido:
                    pagado = await misiones.karma_de_cumplir(
                        conn, user.id, reserva.tipo, sigue_igual=body.sigue_igual
                    )
                    if body.sigue_igual:
                        sumado = pagado  # ya incluye karma_sigue_igual, recortado por el tope
                    else:
                        sumado += pagado
                await misiones.cumplir(conn, user.id, reserva, pagado)
                cumplida = True
        karma = await sumar_karma(conn, user.id, sumado)
    return PrecioCreado(
        precio_id=precio_id,
        karma=karma,
        karma_sumado=sumado,
        primer_precio=primero,
        mision_cumplida=cumplida,
    )


class ConfirmarIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    precision_m: float | None = Field(default=None, ge=0)


class Confirmado(BaseModel):
    karma: int
    karma_sumado: int
    confirmaciones: int
    renovado: bool  # el precio estaba viejo y se guardó de nuevo con la fecha de hoy


@router.post("/precios/{precio_id}/confirmar", response_model=Confirmado)
async def confirmar_precio(
    precio_id: UUID,
    body: ConfirmarIn,
    user: Usuario = Depends(exigir("precio.cargar")),
    pool: asyncpg.Pool = Depends(get_pool),
) -> Confirmado:
    """El «Sí» de la ficha: el precio vigente está bien. Si ya envejeció, además lo renueva."""
    async with pool.acquire() as conn, conn.transaction():
        fila = await conn.fetchrow(
            """
            select p.producto_canonico_id as producto_id, p.local_id, pc.ean,
                   st_distance(l.ubicacion, st_makepoint($2::float8, $3::float8)::geography)
                       as distancia_m
            from precios p
            join locales l on l.id = p.local_id and l.fusionado_en is null
            join productos_canonicos pc on pc.id = p.producto_canonico_id
            where p.id = $1
            """,
            precio_id,
            body.lng,
            body.lat,
        )
        if fila is None:
            raise HTTPException(404, "precio no encontrado")
        producto_id, local_id = fila["producto_id"], fila["local_id"]
        previo = await confirmaciones.estado(conn, producto_id, local_id, user.id)
        await confirmaciones.bloquear_usuarios(conn, user.id, previo["abrio"])
        usuario = await conn.fetchrow("select estado, karma from usuarios where id = $1", user.id)
        if usuario["estado"] == "fusionada":
            raise HTTPException(status_code=403, detail=CUENTA_FUSIONADA)
        await _exigir_cerca(conn, fila["distancia_m"], body.precision_m)
        # El mismo lock que la carga: nadie cambia el precio mientras se vota.
        await conn.execute("select pg_advisory_xact_lock(hashtextextended($1, 0))", fila["ean"])
        actual = await confirmaciones.estado(conn, producto_id, local_id, user.id)
        if actual["precio_id"] != precio_id:
            raise HTTPException(409, detail=PRECIO_CAMBIO)
        if actual["es_mio"]:
            raise HTTPException(
                422,
                detail={"codigo": "precio_propio", "mensaje": "ese precio lo cargaste vos"},
            )
        karma, sumado, renovado = usuario["karma"], 0, False
        if not actual["ya_voto"]:
            viejo = actual["edad_dias"] > int(await config.leer(conn, "umbral_verde_dias"))
            if viejo:
                await _exigir_bajo_limite(conn, user.id)
            pago = await confirmaciones.karma_de_confirmar(
                conn, user.id, "karma_sigue_igual" if viejo else "karma_validar"
            )
            if await confirmaciones.anotar(conn, producto_id, local_id, user.id, "ok"):
                sumado = pago
            if viejo:
                await conn.execute(
                    "insert into precios (producto_canonico_id, local_id, precio, user_id) "
                    "values ($1, $2, $3, $4)",
                    producto_id,
                    local_id,
                    actual["precio"],
                    user.id,
                )
                renovado = True
            karma = await sumar_karma(conn, user.id, sumado)
        final = await confirmaciones.estado(conn, producto_id, local_id, user.id)
    return Confirmado(
        karma=karma,
        karma_sumado=sumado,
        confirmaciones=final["confirmaciones"],
        renovado=renovado,
    )
