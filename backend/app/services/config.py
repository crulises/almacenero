"""Lectura de tunables (`config`) con valor por defecto en código.

Si la clave falta en la base (p. ej. una base nueva sin seed), se usa el default:
el backend no depende de que el seed de desarrollo se haya corrido.
"""

import json
from typing import Any

import asyncpg

DEFAULTS: dict[str, Any] = {
    "geofence_metros": 150,
    "geofence_precision_max_m": 100,  # GPS peor que esto: se pide reintentar
    "radio_precios_m": 5000,  # precios vigentes: solo locales a esta distancia
    # Recientes de la app (corte 20): si no hay precio dentro de `radio_precios_m`, se amplía a
    # este radio y el precio se muestra como referencia (con su distancia), no como de la zona.
    "radio_referencia_km": 300,
    "recientes_max": 10,  # cuántas consultas guarda «Recientes» en el celular
    "ventana_frescura_dias": 30,
    "umbral_verde_dias": 7,
    "umbral_amarillo_dias": 21,
    "alta_locales_abierta": False,  # seguro por defecto: solo admin (Doc 1)
    "max_locales_por_dia": 50,
    "local_duplicado_metros": 50,
    "local_duplicado_similitud": 0.8,
    # Anti-spam (docs/04 §6). Seguro por defecto: sin la fila, se exige invitación.
    "modo_acceso": "solo_invitacion",  # abierto | solo_invitacion | alta_manual
    "auth_altas_por_hora_ip": 10,  # /auth/anonymous, cuenta todos los intentos
    "auth_refresh_por_hora_ip": 120,
    "max_precios_por_hora": 60,
    "max_precios_por_dia": 300,
    # Moderación (docs/04 §9): el karma se compara con `<=`. Son negativos a propósito.
    "karma_primer_precio": 5,  # bonus por cargar el primer precio de un producto (una vez)
    "karma_umbral_aviso": -5,  # desde acá la app avisa; sigue usando todo
    "karma_umbral_restriccion": -15,  # desde acá no puede cargar; sí consultar
    # Cuentas ligables (docs/04-plan-v0.2.md, A): desde este karma la app sugiere ligar a Google.
    "karma_umbral_ligar_cuenta": 3,
    # Misiones (docs/superpowers/specs/2026-12-08-precios-por-refrescar-design.md).
    "mision_ventana_demanda_dias": 30,  # cuánto se mira atrás para contar quién escaneó
    "mision_min_personas": 3,  # personas distintas que escanearon para que sea candidato
    "mision_demanda_karma_min": 0,  # el escaneo de quien tiene menos karma no cuenta
    "mision_demanda_cuenta_dias": 1,  # ni el de una cuenta creada hace menos de esto
    "mision_peso_sin_precio": 3,
    "mision_peso_rojo": 2,
    "mision_peso_amarillo": 1,
    "mision_max_por_visita": 3,
    "mision_reserva_horas": 4,
    "mision_rechazo_dias": 7,  # lo que rechazaste no vuelve en este tiempo
    "mision_ausencia_min_reportes": 2,  # «no lo encuentro» de tantas personas esconde la misión
    "mision_ausencia_dias": 14,
    "karma_mision_sin_precio": 5,  # bonus por cumplir (se suma a karma_por_carga)
    "karma_mision_refrescar": 3,
    "karma_sigue_igual": 1,
    "mision_karma_max_dia": 20,  # tope diario de karma pagado por misiones
    # Confirmaciones (parte C): a quien confirma, a quien cargó (primera vez) y tope diario.
    # Aviso por desvío al cargar: "porcentaje" o "desviaciones" (estándar). Umbral 0 = sin aviso.
    "desvio_modo": "porcentaje",
    "desvio_porcentaje": 50,
    "desvio_desviaciones": 3,
    "karma_validar": 1,
    "karma_confirmado": 1,
    "validacion_karma_max_dia": 10,
    # Mensajes de error editados desde el panel: {codigo_de_regla: texto} (services/reglas.py).
    "mensajes_reglas": {},
    # Moderador (docs/04 §10-D): karma que gana al aprobarse una sugerencia suya.
    "karma_sugerencia_aprobada": 3,
    # Eventos de producto (docs/04 §11.2): tope de filas antes de avisar/exportar (corte 19c) y
    # de lotes por usuario por hora (la app junta los eventos y los manda de a tandas).
    "eventos_max_filas": 100000,
    "max_lotes_eventos_por_hora": 120,
    # Dashboard de admin (docs/04 §11): zona en que se muestran y agrupan las fechas (los instantes
    # siguen en UTC) y ventana de «usuario activo» (hizo una carga en los últimos N días).
    "panel_zona_horaria": "America/Buenos_Aires",
    "dashboard_activo_dias": 7,
    # Exportar eventos (docs/04 §11.4): tope por archivo (el plan Free de Supabase admite 50 MB).
    "eventos_export_filas_por_archivo": 500000,
    # Alias (docs/superpowers/specs/2026-11-25-alias-editable-design.md): qué roles pueden cambiarlo
    # (para abrirlo a todos, sumar "usuario"; el admin siempre puede), tope de cambios por día,
    # y fragmentos prohibidos (sin tildes ni mayúsculas; vacía hasta que el dueño la arme).
    "alias_editable_por_rol": ["moderador", "admin"],
    "alias_max_cambios_por_dia": 3,
    "alias_bloqueados": [],
    # Interruptores del gráfico del historial (corte 24). Apagados por defecto: la función se
    # enciende desde el panel (Configuración › Ajustes) cuando se quiere mostrar. `zoom` = fichas
    # de rango y zoom; `promedios` = elegir ver promedio por mes o año.
    "grafico_zoom_activo": False,
    "grafico_promedios_activo": False,
    # Panel (corte 27): con más categorías que esto, el selector pasa de casillas a una lista que se
    # filtra con selección múltiple.
    "panel_categorias_max_casillas": 20,
}


async def leer(conn: asyncpg.Pool | asyncpg.Connection, clave: str) -> Any:
    valor = await conn.fetchval(
        "select valor::text from config where clave = $1 and rubro is null", clave
    )
    return DEFAULTS.get(clave) if valor is None else json.loads(valor)
