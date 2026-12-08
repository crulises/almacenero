# Precios por refrescar (misiones en el local) — Plan de implementación

> **Para quien ejecute:** usar superpowers:subagent-driven-development (recomendado) o superpowers:executing-plans, tarea por tarea. Los pasos usan casillas (`- [ ]`).

**Objetivo:** pedirle a quien está en un supermercado o despensa habilitado que cargue o refresque los precios que más faltan (misiones), con «Sigue igual» de un toque, dentro de la app.

**Arquitectura:** las misiones se **calculan al pedirlas** (no son filas a cerrar) desde `eventos` (demanda), `precios` (necesidad) y `config` (tunables); solo se guardan la **reserva** por persona y las **respuestas**. Lógica en `backend/app/services/misiones.py`; integridad (checks, únicos) en Postgres. La app suma una barra inferior (Inicio / Misiones con globito) y un aviso en el inicio.

**Stack:** FastAPI + asyncpg + Postgres (migración SQL plana), pytest contra Postgres real; Flutter (`flutter test`); panel `admin-web` (Alpine, HTML/JS estático).

**Spec:** `docs/superpowers/specs/2026-12-08-precios-por-refrescar-design.md` (leerlo antes: fija el algoritmo y las decisiones del dueño).

## Global Constraints

- Castellano rioplatense en toda cadena visible y en docs.
- Todo en UTC (`timestamptz`); hora local solo al mostrar (Doc 2).
- Lógica de negocio en el backend, integridad en Postgres; el cliente habla solo con el backend.
- Migraciones: SQL plano, nombre mayor que la última (`20261209000001_proteger_fusionada_en.sql`); usar `20261210000001_misiones.sql`.
- Tunables nuevos van a `DEFAULTS` de `backend/app/services/config.py` (así el panel los edita sin código). Valores por defecto: `mision_ventana_demanda_dias` 30, `mision_min_personas` 3, `mision_demanda_karma_min` 0, `mision_demanda_cuenta_dias` 1, `mision_peso_sin_precio` 3, `mision_peso_rojo` 2, `mision_peso_amarillo` 1, `mision_max_por_visita` 3, `mision_reserva_horas` 4, `mision_rechazo_dias` 7, `mision_ausencia_min_reportes` 2, `mision_ausencia_dias` 14, `karma_mision_sin_precio` 5, `karma_mision_refrescar` 3, `karma_sigue_igual` 1, `mision_karma_max_dia` 20.
- «No lo encuentro» y «Ahora no» **no pagan karma**. Todo premio exige geofence válido (`_exigir_cerca` de `api/v1/precios.py`) y que el local sea el de la misión.
- No tocar iOS, push, validación (C) ni la base de desarrollo salvo con `make`. Un commit por cambio; rama `feat/precios-por-refrescar`; PR a `main` sin mergear.
- Tests: backend `make test` (o `cd backend && pytest tests/test_misiones*.py`), app `cd app && flutter test`.

## Review Focus

1. Dos personas a la vez en el mismo local reciben misiones **distintas** (reserva sin carrera): test de concurrencia en Task 3.
2. La misma persona que vuelve a pedir recibe **las mismas** hasta que vencen (Task 3).
3. Producto escaneado solo por la misma persona 10 veces cuenta **1** (Task 2).
4. `sigue_igual` sin precio vigente en el local → 422, no un precio inventado (Task 5).
5. Fuera de un local habilitado o con GPS impreciso → respuesta explicada, nunca lista vacía muda ni 500 (Tasks 4 y 11).

---

### Task 1: Migración, tunables y eventos nuevos

**Files:**
- Create: `supabase/migrations/20261210000001_misiones.sql`
- Modify: `backend/app/services/config.py` (DEFAULTS), `backend/app/services/eventos.py` (TIPOS)
- Test: `backend/tests/test_misiones_esquema.py`

**Interfaces — Produces:** columna `locales.misiones_habilitadas boolean not null default false`; `categorias.prioridad_mision numeric not null default 1 check (prioridad_mision > 0)`; tabla `mision_reservas(id uuid pk, usuario_id uuid fk, local_id uuid fk, producto_canonico_id uuid fk, tipo text check in ('sin_precio','refrescar','validar'), vence_en timestamptz, created_at)` con índice único parcial **no** posible sobre `now()`: usar `unique (local_id, producto_canonico_id, tipo)` y reemplazar la fila vencida en el servicio; tabla `mision_respuestas(id, usuario_id, local_id, producto_canonico_id, tipo, respuesta check in ('cumplida','rechazada','no_encontrado'), created_at)` con índice `(local_id, producto_canonico_id, created_at)`. RLS habilitado en ambas (como `eventos`). Tipos de evento `mision.mostrada` y `mision.abierta` con datos `{local_id: UUID str, cantidad: int>=0}` (`entidad`=`local`).

- [ ] **Step 1: test** `test_esquema_de_misiones` verifica las columnas/tablas (consulta a `information_schema`), que `insert` con `tipo='x'` o `respuesta='x'` falle (`asyncpg.CheckViolationError`), y `test_eventos_de_mision` que `POST /v1/eventos` con `mision.mostrada` devuelve 201 y con `{"extra":1}` 422 `evento_datos_invalidos`; y que `GET /v1/admin/config` (admin) lista los 16 tunables con su default.
- [ ] **Step 2:** `cd backend && pytest tests/test_misiones_esquema.py -v` → FAIL.
- [ ] **Step 3:** escribir la migración, los DEFAULTS (valores del bloque Global Constraints) y las dos entradas en `TIPOS`.
- [ ] **Step 4:** correr el test → PASS; `make migrate` documentado solo si hace falta localmente.
- [ ] **Step 5:** commit `feat(db): esquema de misiones, tunables y eventos mision.*`.

### Task 2: Candidatos y puntaje

**Files:** Create `backend/app/services/misiones.py`; Test `backend/tests/test_misiones_motor.py`.

**Interfaces — Produces:**
```python
@dataclass(frozen=True)
class Candidata:
    producto_id: UUID; ean: str; nombre: str
    tipo: Literal["sin_precio", "refrescar"]
    puntaje: float; personas: int
    precio_actual: Decimal | None; edad_dias: int | None
    karma: int  # lo que pagaría cumplirla (config)

async def candidatas(conn: asyncpg.Connection, local_id: UUID, usuario_id: UUID) -> list[Candidata]
```
Devuelve **todas** las candidatas ordenadas por `puntaje` desc y, a igual puntaje, la de precio más viejo primero (sin precio = más viejo). No aplica reservas ni descartes (Task 3).

Reglas (spec «Cómo se calcula»): demanda = `count(distinct usuario_id)` de `eventos` `tipo='producto.escaneado'`, `datos->>'encontrado'='true'`, `ocurrio_en` dentro de `mision_ventana_demanda_dias`, excluyendo usuarios con `karma < mision_demanda_karma_min` o `created_at` de hace menos de `mision_demanda_cuenta_dias`; mínimo `mision_min_personas`; el producto debe tener precio en algún local. Necesidad: sin precio en el local → `sin_precio` (peso `mision_peso_sin_precio`); último precio del local con frescura `rojo` → peso `mision_peso_rojo`, `amarillo` → `mision_peso_amarillo` (usar `services/frescura.clasificar` con los umbrales de `config`); verde no entra. Puntaje = personas × peso × `max(prioridad_mision)` de las categorías del producto (1 si no tiene).

- [ ] **Step 1: tests** (arman usuarios/eventos/precios con `tests/db.sql`, locales con nombre `mis-…` y limpieza en fixture): `test_la_misma_persona_cuenta_una_vez` (10 escaneos de 1 usuario con `min_personas=2` → sin candidata), `test_sin_precio_pesa_mas_que_rojo_y_amarillo`, `test_verde_no_es_candidato`, `test_escaneo_no_encontrado_no_cuenta`, `test_cuenta_nueva_no_infla_la_demanda`, `test_producto_sin_precio_en_ningún_local_no_es_candidato`, `test_rubro_prioritario_sube_el_puntaje` (prioridad 2 duplica), `test_desempata_el_mas_viejo`.
- [ ] **Step 2:** correr → FAIL. **Step 3:** implementar con una consulta SQL por tipo de necesidad y combinarlas en Python. **Step 4:** PASS. **Step 5:** commit `feat(misiones): candidatas y puntaje`.

### Task 3: Reserva, rechazos y ausencias

**Files:** Modify `backend/app/services/misiones.py`; Test `backend/tests/test_misiones_reserva.py`.

**Interfaces — Consumes:** `candidatas`. **Produces:**
```python
@dataclass(frozen=True)
class Mision:  # Candidata + id de reserva
    id: UUID; candidata: Candidata; vence_en: datetime

async def obtener(conn, usuario_id: UUID, local_id: UUID) -> list[Mision]
async def responder(conn, usuario_id: UUID, mision_id: UUID, respuesta: Literal["rechazada","no_encontrado"]) -> None
async def cumplir(conn, usuario_id: UUID, local_id: UUID, producto_id: UUID, tipo_mision: str | None) -> Mision | None
```
`obtener`: bloquea con `pg_advisory_xact_lock(hashtextextended('misiones:'||local_id, 0))`; borra reservas vencidas del local; devuelve las reservas vivas de la persona; si faltan para `mision_max_por_visita`, completa con candidatas **no reservadas por otra persona viva**, no rechazadas por ella en `mision_rechazo_dias`, y no «no encontrado» por `>= mision_ausencia_min_reportes` personas distintas en `mision_ausencia_dias`; inserta reservas con `vence_en = now() + mision_reserva_horas`. Una reserva cuyo precio ya quedó fresco (misión cumplida por otro) se descarta al devolver. `responder` registra en `mision_respuestas` y libera la reserva. `cumplir` marca `cumplida`, libera la reserva y devuelve la misión si era de esa persona y del tipo coincidente (para el bonus).

- [ ] **Step 1: tests:** `test_dos_personas_reciben_misiones_distintas` (con `asyncio.gather` sobre dos conexiones), `test_la_misma_persona_recibe_las_mismas`, `test_vencida_se_libera`, `test_rechazada_no_vuelve_en_la_ventana`, `test_no_encontrado_se_esconde_recién_con_dos_personas`, `test_si_otro_refresco_la_misión_se_cae`, `test_responder_ajena_da_404` (ValueError → el endpoint lo traduce).
- [ ] **Step 2–4:** FAIL → implementar → PASS. **Step 5:** commit `feat(misiones): reserva por persona, rechazos y ausencias`.

### Task 4: Endpoints `GET /v1/misiones` y `POST /v1/misiones/{id}/responder`

**Files:** Create `backend/app/api/v1/misiones.py`; Modify `backend/app/api/v1/__init__.py` (incluir router); Test `backend/tests/test_misiones_api.py`.

**Interfaces — Produces:**
`GET /v1/misiones?lat&lng&precision_m` (auth `current_user`, `exigir_carga`) →
```json
{"estado": "ok|sin_ubicacion_precisa|fuera_de_local|local_no_habilitado",
 "mensaje": "texto para mostrar",
 "local": {"id": "...", "nombre": "..."} | null,
 "cantidad": 3,
 "misiones": [{"id","ean","nombre","marca","tipo","motivo","karma","precio_actual","edad_dias","vence_en"}]}
```
Local = el verificado y no fusionado más cercano dentro de `geofence_metros` (misma precisión que `_exigir_cerca`, pero **sin 403**: devuelve `estado`). `local_no_habilitado` si `misiones_habilitadas` es false. `motivo`: «Nadie lo cargó acá todavía» / «Precio de hace N días». `POST /misiones/{id}/responder` body `{respuesta}` → 204. Rate limit `limitar("misiones:{uid}", 60/hora)`.

- [ ] **Step 1: tests:** los cuatro `estado`, `test_ok_devuelve_hasta_3_con_motivo`, `test_responder_rechazada_204_y_ya_no_vuelve`, `test_otra_persona_no_puede_responder_la_mía` (404), `test_restringida_403`.
- [ ] **Step 2–4:** FAIL → implementar → PASS. **Step 5:** commit `feat(api): GET /v1/misiones y responder`.

### Task 5: Cumplir una misión y «Sigue igual» en `POST /v1/precios`

**Files:** Modify `backend/app/api/v1/precios.py`; Test `backend/tests/test_misiones_karma.py`.

**Interfaces:** `PrecioIn.precio` pasa a opcional; se suman `mision_id: UUID | None` y `sigue_igual: bool = False`. Validación: exactamente uno de `precio` o `sigue_igual=true` (422 si no). Con `sigue_igual`, el servidor toma el **último precio del producto en ese local** (422 `sin_precio_vigente` si no hay) y lo reinserta. `PrecioCreado` suma `mision_cumplida: bool = False`. Karma: carga con `mision_id` válida de esa persona y local → `karma_por_carga` + `karma_mision_<tipo>`; `sigue_igual` → solo `karma_sigue_igual` (con misión o sin ella), 0 si es repetición del mismo usuario dentro de `ventana_frescura_dias` (misma regla anti-farmeo). Todo bonus de misión se recorta al tope diario `mision_karma_max_dia` (suma de lo pagado hoy por misiones: usar `mision_respuestas` de hoy con su `karma`, **agregar columna `karma int not null default 0` en la migración de Task 1**). Llamar `misiones.cumplir`.

- [ ] **Step 1: tests:** `test_carga_con_mision_suma_bonus_de_sin_precio`, `test_sigue_igual_copia_el_ultimo_precio_y_suma_1`, `test_sigue_igual_sin_precio_vigente_422`, `test_sigue_igual_repetido_no_suma`, `test_sigue_igual_exige_geofence` (403 `fuera_de_rango`), `test_tope_diario_de_karma_de_misiones`, `test_mision_ajena_no_da_bonus`, y que la carga normal sin misión no cambia (regresión: `test_primer_precio.py` y `test_precios.py` siguen en verde).
- [ ] **Step 2–4:** FAIL → implementar → PASS (`pytest tests/test_precios.py tests/test_primer_precio.py tests/test_anti_spam.py tests/test_misiones_karma.py`). **Step 5:** commit `feat(precios): cumplir misiones y «sigue igual»`.

### Task 6: Admin — locales habilitados, rubros prioritarios, tablero

**Files:** Modify `backend/app/api/v1/admin/locales.py` (`LocalPatch`/`LocalAdminOut`/`_INSTANTANEA`: `misiones_habilitadas`; registrar en auditoría como los otros cambios; permiso `local.editar`), `backend/app/api/v1/admin/categorias.py` (+ `prioridad_mision` en `CategoriaOut` y `PATCH /categorias/{id}` con `{prioridad_mision}`, permiso `categoria.editar`), Create `backend/app/api/v1/admin/misiones.py` + registrar en el router admin (`GET /admin/misiones/resumen?dias=30`, permiso `dashboard.ver`) devolviendo `{mostradas, abiertas, cumplidas, rechazadas, no_encontrado, por_local:[{local_id,nombre,cumplidas,rechazadas}]}` desde `eventos` y `mision_respuestas`; validación en `admin/config.py`: `mision_min_personas`, `mision_max_por_visita`, `mision_reserva_horas` ≥ 1 (422 «tiene que ser al menos 1»). Test `backend/tests/test_misiones_admin.py`.

- [ ] **Step 1: tests:** admin prende/apaga el local y queda en auditoría; usuario común 403; prioridad ≤ 0 → 422; resumen cuenta bien con datos sembrados; `PUT /admin/config/mision_max_por_visita` con 0 → 422.
- [ ] **Step 2–4:** FAIL → implementar → PASS. **Step 5:** commit `feat(admin): locales habilitados, rubros prioritarios y tablero de misiones`.

### Task 7: Panel web

**Files:** Modify `admin-web/public/index.html`, `admin-web/public/app.js` (seguir el patrón de las vistas existentes y el componente de pestañas del corte 26).

Agregar: interruptor «Misiones» en el detalle/lista de locales; campo «Prioridad para misiones» en la categoría; sección «Misiones» (en Operación) con el tablero y un enlace a Configuración filtrada por `mision_`. Sin test automático (no hay suite del panel): verificar a mano levantando `make admin-web` y anotar en el PR qué se probó.

- [ ] **Step 1:** implementar. **Step 2:** `make lint`. **Step 3:** commit `feat(panel): misiones (locales, prioridad, tablero)`.

### Task 8: App — datos (repositorio, modelos, deps)

**Files:** Create `app/lib/data/mision_repository.dart`, `app/lib/domain/mision.dart`; Modify `app/lib/data/price_repository.dart` (`cargar` suma `String? misionId`; nuevo `sigueIgual({ean, localId, ubicacion, misionId})` → `PrecioCargado` con `misionCumplida`), `app/lib/app_deps.dart` (`loadMisiones`, `responderMision`, `sigueIgual`; defaults de prueba `_sinMisiones` que devuelve estado `fuera_de_local`), `app/lib/main.dart` (cablear). Test `app/test/mision_repository_test.dart`, ampliar `price_repository_test.dart`.

**Interfaces — Produces:**
```dart
enum EstadoMisiones { ok, sinUbicacionPrecisa, fueraDeLocal, localNoHabilitado }
class Mision { String id, ean, nombre, tipo, motivo; String? marca, precioActual; int karma; ... }
class MisionesRespuesta { EstadoMisiones estado; String mensaje; ({String id, String nombre})? local; int cantidad; List<Mision> misiones; }
Future<MisionesRespuesta> MisionRepository.pedir(Ubicacion u)
Future<void> MisionRepository.responder(String id, String respuesta) // 'rechazada' | 'no_encontrado'
```
- [ ] **Step 1: tests** (con `MockClient` como en `price_repository_test.dart`): parseo de los 4 estados, `pedir` manda `lat/lng/precision_m`, `responder` hace POST a `/misiones/{id}/responder`, `sigueIgual` manda `sigue_igual: true` sin `precio`, `cargar` con `misionId` lo incluye.
- [ ] **Step 2–4:** FAIL → implementar → PASS (`cd app && flutter test test/mision_repository_test.dart test/price_repository_test.dart`). **Step 5:** commit `feat(app): repositorio de misiones y «sigue igual»`.

### Task 9: App — barra inferior, globito y aviso en el inicio

**Files:** Create `app/lib/ui/inicio_shell.dart` (Scaffold con `NavigationBar`: Inicio / Misiones con `Badge`), `app/lib/ui/misiones_aviso.dart` (tarjeta cerrable); Modify `app/lib/main.dart` (la raíz pasa a ser el shell, que contiene el `HomeScreen` actual sin cambiarlo), `app/lib/ui/home_screen.dart` (recibe el aviso opcional arriba, sin tocar el resto). Test `app/test/inicio_shell_test.dart`.

El shell pide `loadMisiones` al abrir y al volver a primer plano (`WidgetsBindingObserver`, una vez por reanudación y como mucho cada 2 min), guarda `cantidad` y registra `mision.mostrada`. Sin ubicación o error de red: globito oculto, sin bloquear nada.

- [ ] **Step 1: tests:** globito con la cuenta cuando `ok` y `cantidad=3`; sin globito si `fueraDeLocal`; el aviso dice «Estás en {local} · 3 misiones» y se cierra; tocar la pestaña muestra la pantalla de misiones; un error de red no rompe el inicio; `widget_test.dart` existente sigue verde.
- [ ] **Step 2–4:** FAIL → implementar → PASS (`flutter test`). **Step 5:** commit `feat(app): barra inferior con misiones y aviso en el inicio`.

### Task 10: App — pantalla de misiones y acciones

**Files:** Create `app/lib/ui/misiones_screen.dart`; Test `app/test/misiones_screen_test.dart`.

Tarjeta por misión: nombre/marca, motivo, karma («+5»), acciones **Cargar** (abre `PriceScreen` con el local de la misión y `misionId`; al volver con `PrecioCargado` quita la tarjeta y avisa karma), **Sigue igual** (solo `refrescar`; llama `sigueIgual`, quita la tarjeta, avisa «+1 karma»), **No lo encuentro** y **Ahora no** (`responder`, quitan la tarjeta; el texto de «No lo encuentro» aclara que no suma karma). Estados: los tres de error/espera con su `mensaje` y un botón «Reintentar»; `ok` con 0 misiones dice «Por ahora no hay nada para refrescar acá». Errores `fuera_de_rango`/`precision_baja` del envío se muestran con el mensaje del backend.

- [ ] **Step 1: tests:** las cuatro acciones llaman a la dep correcta y retiran la tarjeta; «Sigue igual» no aparece en `sin_precio`; cada estado no-`ok` muestra su mensaje (nunca lista vacía muda); error de envío deja la tarjeta.
- [ ] **Step 2–4:** FAIL → implementar → PASS. **Step 5:** commit `feat(app): pantalla de misiones`.

### Task 11: App — «¿Sigue igual?» en la fila del precio de la ficha

**Files:** Modify `app/lib/ui/product_screen.dart` (fila de precio, cerca de `colorFrescura`/`etiquetaFrescura`, línea ~487), Test `app/test/product_sigue_igual_test.dart`.

Botón «¿Sigue igual?» en la fila de un precio **amarillo o rojo** (no vencido tampoco queda excluido: vencido también) cuyo local sea el más cercano a menos de `geofence` (la app no conoce el radio: mostrar el botón siempre que haya ubicación y dejar que el backend responda `fuera_de_rango` con su mensaje). Al tocar: `sigueIgual`, recarga precios y avisa karma. Sin ubicación el botón no aparece.

- [ ] **Step 1: tests:** aparece en amarillo/rojo y no en verde; tocarlo llama `sigueIgual` con el local de esa fila y recarga; error `fuera_de_rango` muestra el mensaje del backend.
- [ ] **Step 2–4:** FAIL → implementar → PASS. **Step 5:** commit `feat(app): «¿Sigue igual?» en la ficha del producto`.

### Task 12: Docs, verificación y PR

**Files:** Modify `docs/04-plan-v0.2.md` (parte B: estado «hecha», decisiones, qué probar en el celular, pendientes: push 0.4, validación C, retención de karma de «sigue igual»), `docs/02-spec-tecnico.md` (sección «Misiones (corte 28)» con endpoints, tablas y tunables), `docs/01-producto-vision.md` (regla de comportamiento «Misiones»), `CLAUDE.md` (enlace al spec nuevo), `docs/10-roadmap.md` si corresponde.

- [ ] **Step 1:** `make lint && make test` → todo verde (pegar el resumen en el PR).
- [ ] **Step 2:** actualizar docs. **Step 3:** commit `doc: parte B (misiones) en docs/04, Doc 1 y Doc 2`.
- [ ] **Step 4:** `git push -u origin feat/precios-por-refrescar` y `gh pr create` hacia `main` (sin mergear); luego `get_status`/`bind_pr` de la herramienta de PR.

## Auto-revisión

- **Cobertura del spec:** motor y algoritmo (T2–T3), endpoints (T4), recompensa y anti-spam (T5), datos y migración (T1), eventos nuevos (T1), admin y panel (T6–T7), barra/globito/aviso (T9), pantalla de misiones y «No lo encuentro» (T10), «Sigue igual» en ficha (T11), docs/PR (T12). `validar` queda previsto solo en el `check` de la migración.
- **Consistencia de tipos:** `Candidata` (T2) → `Mision` (T3) → JSON de T4 → `Mision` Dart (T8); `misionId`/`sigue_igual` coinciden entre T5, T8 y T10; `karma` de `mision_respuestas` se agrega en T1 y se usa en T5.
- **Proporción:** el plan fija nombres, firmas, valores y tests; los cuerpos los escribe quien ejecute.
