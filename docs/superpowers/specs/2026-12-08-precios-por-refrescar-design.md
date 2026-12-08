# Parte B — Precios por refrescar: misiones en el local (0.2.x)

Estado: **diseño para aprobar** (2026-12-08). Plan del release: `docs/04-plan-v0.2.md`, parte B. Principios:
`docs/10-roadmap.md` (la app es guía, no tracker financiero; el orden de precios no se vende).
Ante una duda de comportamiento gana el Doc 1; ante una duda técnica, el Doc 2.

## Intención

Con pocos usuarios la frescura no se sostiene sola. Hay que **pedirle** a quien está parado en un local que
cargue lo que más falta: el producto muy consultado que ese local no tiene, o el precio que ya venció.
Es una **misión**: chica, concreta (1 a 3 toques), con karma, que se puede ignorar sin culpa. La app sigue
siendo, ante todo, para consultar precios.

## Qué entra y qué no

Entra (B):
- Motor de misiones (algoritmo, reserva por persona, respuestas guardadas) y su parte de admin
  (parámetros, rubros prioritarios, locales habilitados).
- Tipos `sin_precio` y `refrescar`.
- «Sigue igual» (carga fácil): un toque que guarda un precio nuevo con el mismo valor. Está en la misión **y**
  en la fila del precio de la ficha cuando el precio ya envejeció (amarillo/rojo).
- Entrega **dentro de la app**: barra inferior con pestaña «Misiones» y globito con la cuenta, y un aviso en
  el inicio al estar en un local habilitado.
- Respuestas de la persona (cumplida / «ahora no» / «no lo encuentro») guardadas como métrica.

No entra:
- **Push o aviso por ubicación con la app cerrada** (permiso «siempre», FCM): es el 0.4. El endpoint queda
  pensado para que un push lo use sin cambios.
- **Validar un precio dudoso** y misiones en partes (el refresco de uno genera validación para otro): es C.
  El motor deja el tipo `validar` previsto en el esquema, sin implementarlo.
- Gamificación completa (insignias, rachas, perfil) y rediseño global de la UI: 0.3.
- iOS.

Anti-objetivo: que la lista se vuelva un incentivo a cargar basura. Ante la duda, premiar menos.

## Decisiones tomadas con el dueño

1. **Camino 1**: entrega dentro de la app; push al 0.4.
2. **Las misiones se calculan, no se guardan como filas a cerrar.** Si nadie las hace no pasa nada: no hay
   vencimiento ni cola que crezca. Se «cumple» sola cuando el precio queda fresco. Lo único que se guarda
   es la **reserva** por persona (con vencimiento corto) y sus **respuestas**.
3. **Sin competencia** (el primero que llega se la lleva): premia correr. El estado compartido hace de
   «aprobada»: si alguien refrescó, a los demás se les cae la misión.
4. **Se puede rechazar o ignorar**, y se registra. Es una métrica para saber a quién ofrecerle misiones más
   adelante (dato para el 0.3/0.4; en B solo se guarda y se muestra en el panel).
5. **Solo supermercados y despensas variadas al inicio** (ahí es más probable que el catálogo esté).
6. Candidatos: productos **escaneados por personas distintas** en la ventana, con `encontrado=true`.
7. El algoritmo se va a tunear mucho: **todo lo tunable va a `config` y se edita desde el panel**.
8. La barra inferior arranca con **dos pestañas: Inicio y Misiones**. El inicio actual queda como está.
9. «No lo tienen acá» es un **arma de doble filo** (en un local grande, simplemente no lo encontraste): se
   llama **«No lo encuentro»**, no paga karma y se trata como señal débil (ver abajo).

## Cómo se calcula (el algoritmo)

**Local en el que estás.** El servidor lo resuelve con lo que ya hay: el local **verificado y habilitado**
más cercano dentro de `geofence_metros`, con la misma precisión mínima de GPS que usa cargar un precio. Fuera
de un local habilitado: no hay misiones («Acercate a un supermercado o despensa»), sin lista vacía confusa.

**Candidatos.** Para el local L: productos con `producto.escaneado` (`encontrado=true`) en los últimos
`mision_ventana_demanda_dias` (30), por al menos `mision_min_personas` (3) **personas distintas**
(`usuario_id`), que además tienen precio en algún local (para no pedir cosas que nadie sabe si existen).
Los escaneos de cuentas con menos de `mision_demanda_karma_min` de karma o creadas hace menos de
`mision_demanda_cuenta_dias` no cuentan (frena inflar la demanda).

**Necesidad** (en L):
- sin precio en L → `sin_precio`, peso `mision_peso_sin_precio` (3);
- precio en L pasado el umbral amarillo (rojo) → `refrescar`, peso 2;
- precio amarillo → `refrescar`, peso 1;
- verde → no es candidato.

**Puntaje** = personas distintas × peso de necesidad × multiplicador de rubro (`categorias` con prioridad,
editable en el panel; 1 por defecto).

**Se descartan** los que L ya reservó a otra persona (reserva viva), los que esta persona rechazó en los
últimos `mision_rechazo_dias`, y los que `mision_ausencia_min_reportes` (2) personas distintas dijeron «no lo
encuentro» en `mision_ausencia_dias` (la señal es débil: dos personas, no una).

**Entrega.** Hasta `mision_max_por_visita` (3), por puntaje. Se **reservan** a la persona
`mision_reserva_horas` (4): la misma persona, al volver a pedir, recibe las mismas; otra persona en el mismo
local recibe otras. Con variedad: a igual puntaje, desempata el más viejo.

## Recompensa y anti-spam

- Cumplir una misión suma `karma_por_carga` (si es una carga) **más** un bonus por tipo
  (`karma_mision_sin_precio` 5, `karma_mision_refrescar` 3). «Sigue igual» suma solo
  `karma_sigue_igual` (1): es un toque, no una carga.
- Tope de karma por misiones por día (`mision_karma_max_dia`, 20) y los topes de carga que ya existen.
- Todo premio exige **geofence válido** y que el local sea el de la misión.
- «No lo encuentro» y «Ahora no» no suman nada: la salida honesta no se paga (si se pagara, se usaría de
  atajo).
- **Riesgo conocido, asumido en B:** un «sigue igual» falso crea un precio fresco falso hasta que exista la
  validación (C). Mitigación: karma chico y tope diario; en C se agrega que el karma completo llegue cuando
  otra persona lo confirma. Hasta entonces la fecha del precio y quién lo cargó siguen visibles.
- **Riesgo conocido:** la demanda sale de `eventos`, cuya retención (`eventos_max_filas`) puede recortar la
  ventana; se documenta, no se resuelve acá.

## Datos y backend

- **Migración** (SQL plano): `locales.misiones_habilitadas boolean not null default false`
  (el admin la prende por local; el builder revisa si `local_fuentes.datos` trae el rubro de OSM para
  ofrecer prenderla en masa); `categorias.prioridad_mision numeric not null default 1`;
  tabla `mision_reservas` (usuario, local, producto, tipo, `vence_en`, único por local-producto-tipo vivo)
  y tabla `mision_respuestas` (usuario, local, producto, tipo, respuesta `cumplida|rechazada|no_encontrado`,
  fecha). Los tipos son un `check` que admite `validar` para C.
- **Eventos nuevos** (sin migración, registro de `services/eventos.py`): `mision.mostrada` y
  `mision.abierta`, para medir qué se ignora.
- **Servicio** `services/misiones.py` (lógica de negocio en el backend, no en Postgres).
- **Endpoints** (`/v1`): `GET /misiones?lat&lng&precision` (calcula, reserva y devuelve misiones, el local y
  la cuenta para el globito), `POST /misiones/{id}/responder` (`rechazada` | `no_encontrado`),
  y `POST /precios` acepta `mision_id` y `sigue_igual`.
- **Panel:** sección «Misiones» (parámetros arriba, rubros prioritarios, locales habilitados, tablero
  simple con mostradas / cumplidas / rechazadas / «no lo encuentro»). Reutiliza el editor de parámetros
  del corte 26.

## App

- Barra inferior **Inicio / Misiones (●N)**. El globito se actualiza al abrir la app y al volver a primer
  plano, nunca en bucle.
- **Inicio:** si estás en un local habilitado y hay misiones, un aviso arriba («Estás en Día Sur · 3
  misiones»), cerrable. El resto del inicio no cambia.
- **Misiones:** tarjetas con producto, motivo («Precio de hace 24 días», «Nadie lo cargó acá todavía»),
  karma que da y tres acciones: **Cargar**, **Sigue igual** (solo `refrescar`), **No lo encuentro / Ahora no**.
  Cargar reutiliza el flujo actual con el precio precargado.
- **Ficha:** en la fila del precio amarillo o rojo, botón «¿Sigue igual?».
- Sin ubicación o fuera de un local habilitado: el mensaje dice por qué, nunca una lista vacía muda.

## Pruebas

Backend (pytest contra Postgres real): candidatos y puntaje, reserva y no repetir entre personas,
rechazo y «no lo encuentro» (umbral), topes, geofence, `sigue_igual`, tipos desconocidos. App (flutter
test): barra y globito, tarjeta de aviso, pantalla de misiones y los tres estados vacíos.

## Enfoques considerados

1. **Dentro de la app (elegido):** sin permisos nuevos y se prueba ya.
2. Push por ubicación: es el 0.4 y exige permiso «siempre» y FCM; con pocos usuarios no vale el costo.
3. Solo una lista aparte: la persona tiene que ir a buscarla; no cumple lo pedido.

## A criterio de quien construye

Textos de la UI, orden exacto de la tarjeta, valores por defecto de `config` (los de arriba son punto de
partida), nombres de columnas e índices.

## Decisiones que tomé yo (revisalas)

- «Sigue igual» **no retiene karma** en B (la retención condicionada a una confirmación es de C).
- «No lo encuentro» **no paga** y necesita 2 personas distintas para esconder la misión por un tiempo.
- La reserva dura 4 h y la misma persona recibe siempre las mismas.
- Cualquier cuenta no restringida puede recibir misiones, anónima o ligada; el karma solo pesa en la demanda.
