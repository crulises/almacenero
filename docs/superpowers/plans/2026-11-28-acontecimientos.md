# Acontecimientos en el gráfico (corte 23) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Que el admin cargue «acontecimientos» (fecha + texto, globales o acotados por categoría) y la app los dibuje como líneas verticales tocables en el gráfico del historial por local.

**Architecture:** Migración SQL plana con 4 tablas (`categorias`, `productos_categorias`, `acontecimientos`, `acontecimientos_categorias`); servicio + routers FastAPI (admin y lectura para la app); panel con «Configuración › Parámetros › Categorías» y sección «Acontecimientos»; en la app, un método del repositorio de precios, una dependencia nueva en `AppDeps` y las `marcas` que `GraficoPrecios` ya acepta.

**Tech Stack:** Postgres (SQL plano), FastAPI + asyncpg, pytest contra Postgres real (base descartable), admin-web (Alpine + HTML estático), Flutter.

**Spec:** `docs/superpowers/specs/2026-11-28-acontecimientos-design.md`

## Global Constraints

- Vocabulario: «acontecimiento» y «categoría» (= rubro). Nunca «hito» en código, API ni textos.
- Migraciones = SQL plano; la lógica de negocio va en el backend (`services/`), la integridad en Postgres.
- Fechas de acontecimiento: `date` (día calendario local), serializada `YYYY-MM-DD`; en la app se dibuja a la medianoche local de ese día.
- Texto: 1–120 caracteres. Nombre de categoría: 1–60, único sin distinguir mayúsculas.
- Permisos solo admin: `acontecimiento.editar`, `categoria.editar`. Toda alta/edición/baja pasa por `auditoria.registrar` en la misma transacción.
- Regla de aplicabilidad: activo Y (sin categorías O comparte ≥1 con el producto). Un acotado no aplica a un producto sin clasificar.
- Como mucho **un** acontecimiento por día en la respuesta a la app, elegido de forma estable: `order by fecha, md5(id::text || fecha::text)`.
- Borrar una categoría que acota acontecimientos: 409 (nunca se vuelve global sin aviso).
- Tests de backend: `make test` (base descartable). **Nunca** `supabase db reset` ni nada destructivo sobre la base real.
- Mensajes y textos de UI en español rioplatense.

## Review Focus

- Un acontecimiento acotado y un producto sin categorías no se ven (test en Task 4).
- Dos acontecimientos el mismo día: la respuesta trae uno, siempre el mismo entre pedidos (Task 4).
- Borrar una categoría usada por un acontecimiento: 409 y el acontecimiento sigue acotado (Task 2).
- Falla de red al pedir acontecimientos: el historial se ve igual, sin líneas (Task 7).
- Marca fuera del rango de fechas del gráfico, o con un solo precio: no se dibuja ni rompe (Task 7).
- Texto de 120 caracteres en el globo: no desborda la pantalla (Task 7).

---

### Task 1: Migración, permisos y categoría de prueba

**Files:**
- Create: `supabase/migrations/20261205000001_acontecimientos.sql`
- Modify: `backend/app/services/permisos.py` (agregar las dos capacidades a `admin`)
- Test: `backend/tests/test_acontecimientos_esquema.py`

**Interfaces:**
- Produces: tablas `categorias(id uuid pk default gen_random_uuid(), nombre text not null check (length(nombre) between 1 and 60), creado_en timestamptz default now())` con índice único `categorias_nombre_unico on lower(nombre)`; `productos_categorias(producto_id uuid → productos_canonicos on delete cascade, categoria_id uuid → categorias on delete cascade, primary key (producto_id, categoria_id))`; `acontecimientos(id uuid pk, fecha date not null, texto text not null check (length(texto) between 1 and 120), activo boolean not null default true, creado_por uuid → usuarios, creado_en, actualizado_en timestamptz default now())`; `acontecimientos_categorias(acontecimiento_id → acontecimientos on delete cascade, categoria_id → categorias on delete restrict, pk compuesta)`. Fila inicial en `categorias`: «Lácteos y refrigerados» (`on conflict do nothing`).
- Produces: capacidades `acontecimiento.editar`, `categoria.editar` en `CAPACIDADES["admin"]`.

- [ ] **Step 1: Test del esquema** en `test_acontecimientos_esquema.py` (usa `tests.db.sql`/`fila`): `test_categoria_nombre_unico_sin_distinguir_mayusculas` (insertar «Lácteos x» y «LÁCTEOS X» → la segunda falla), `test_no_se_borra_categoria_que_acota_un_acontecimiento` (delete → error de FK), `test_borrar_producto_o_acontecimiento_limpia_sus_uniones`, `test_texto_vacio_o_de_121_caracteres_falla`, `test_categoria_de_prueba_existe` (`select 1 from categorias where nombre = 'Lácteos y refrigerados'`). Limpiar lo creado en un fixture de módulo.
- [ ] **Step 2: Correr** `cd backend && ../backend/.venv/bin/pytest tests/test_acontecimientos_esquema.py -v` (o `make test`): Expected FAIL (tablas inexistentes).
- [ ] **Step 3: Escribir la migración** con las definiciones de Interfaces, comentando el porqué del `restrict`; y las dos capacidades en `permisos.py`.
- [ ] **Step 4: Correr** el test: Expected PASS. Correr también `tests/test_permisos.py` (que no rompa el mapa de capacidades).
- [ ] **Step 5: Commit** `feat(db): tablas de acontecimientos y categorías`.

### Task 2: Categorías (servicio y endpoints de admin)

**Files:**
- Create: `backend/app/services/categorias.py`, `backend/app/api/v1/admin/categorias.py`
- Modify: `backend/app/api/v1/admin/__init__.py` (importar e incluir `categorias.router` con `dependencies=_acceso`, como los demás)
- Test: `backend/tests/test_categorias.py`

**Interfaces:**
- Produces (todos con `exigir("categoria.editar")`):
  - `GET /v1/admin/categorias` → `list[CategoriaOut]`, `CategoriaOut{id: UUID, nombre: str, productos: int, acontecimientos: int}`, orden por nombre.
  - `POST /v1/admin/categorias` body `{nombre}` → 201 `CategoriaOut`; nombre repetido (sin distinguir mayúsculas) → 409; vacío/>60 → 422. Se recorta con `strip()`.
  - `PATCH /v1/admin/categorias/{id}` body `{nombre}` → `CategoriaOut`; 404 si no existe; 409 si repite.
  - `DELETE /v1/admin/categorias/{id}` → 204; 409 «la categoría acota N acontecimiento(s)» si hay alguno; sus uniones con productos se borran en cascada; 404 si no existe.
  - `GET /v1/admin/categorias/{id}/productos?limit=50&offset=0` → `Pagina[ProductoDeCategoriaOut{ean, nombre, marca}]` (usar `paginas.Pagina`), solo lectura.
- Auditoría: acciones `categoria.crear`, `categoria.renombrar` (antes/después), `categoria.borrar`, entidad `categoria`.

- [ ] **Step 1: Tests** (patrón de `test_productos_locales.py`: fixture `admin` con `hacer_admin`, cliente `client`): `test_crear_listar_renombrar_borrar`, `test_nombre_repetido_da_409_aunque_cambie_la_capitalizacion`, `test_usuario_comun_recibe_403`, `test_borrar_con_acontecimiento_da_409_y_no_borra` (crear el acontecimiento con SQL directo), `test_productos_de_la_categoria_paginados` (asignar 3 productos con SQL a una categoría; `total == 3`, `limit=2` trae 2), `test_deja_rastro_en_auditoria` (fila en `auditoria_admin` con `accion = 'categoria.crear'`).
- [ ] **Step 2: Correr** `pytest tests/test_categorias.py -v`: Expected FAIL (404 en las rutas).
- [ ] **Step 3: Implementar** servicio (funciones `listar`, `crear`, `renombrar`, `borrar`, `productos` con `asyncpg.Pool`; errores como `HTTPException`) y router; las escrituras en `async with pool.acquire() as conn, conn.transaction()` junto con `auditoria.registrar`. `productos` y `acontecimientos` de `CategoriaOut` por subconsulta `count(*)`.
- [ ] **Step 4: Correr** el test: Expected PASS; `ruff check backend` limpio.
- [ ] **Step 5: Commit** `feat(backend): ABM de categorías en el panel`.

### Task 3: Acontecimientos (servicio y endpoints de admin)

**Files:**
- Create: `backend/app/services/acontecimientos.py`, `backend/app/api/v1/admin/acontecimientos.py`
- Modify: `backend/app/api/v1/admin/__init__.py` (incluir el router)
- Test: `backend/tests/test_acontecimientos_admin.py`

**Interfaces:**
- Consumes: `categorias` y tablas de Task 1; `auditoria.registrar`.
- Produces (todos con `exigir("acontecimiento.editar")`):
  - `AcontecimientoOut{id: UUID, fecha: date, texto: str, activo: bool, categorias: list[CategoriaRef{id: UUID, nombre: str}]}`.
  - `GET /v1/admin/acontecimientos` → `list[AcontecimientoOut]`, `fecha desc, creado_en desc`.
  - `POST /v1/admin/acontecimientos` body `{fecha: date, texto: str (1..120), activo: bool = true, categoria_ids: list[UUID] = []}` → 201; `categoria_ids` inexistentes → 422 «categoría inexistente»; `creado_por` = el admin.
  - `PATCH /v1/admin/acontecimientos/{id}` mismos campos, todos opcionales; si viene `categoria_ids` **reemplaza** el conjunto (lista vacía = pasa a global); actualiza `actualizado_en`; 404 si no existe.
  - `DELETE /v1/admin/acontecimientos/{id}` → 204; 404.
- Auditoría: `acontecimiento.crear|editar|borrar`, entidad `acontecimiento`, con antes/después.

- [ ] **Step 1: Tests**: `test_alta_global_y_acotada`, `test_editar_reemplaza_categorias_y_vacio_lo_vuelve_global`, `test_desactivar`, `test_borrar`, `test_categoria_inexistente_da_422`, `test_texto_de_121_caracteres_da_422`, `test_usuario_comun_403`, `test_auditoria_en_alta_y_baja`.
- [ ] **Step 2: Correr** `pytest tests/test_acontecimientos_admin.py -v`: Expected FAIL.
- [ ] **Step 3: Implementar** servicio y router (la lista de categorías por acontecimiento con una sola consulta agregada `jsonb_agg`, no una por fila; escritura + uniones + auditoría en una transacción).
- [ ] **Step 4: Correr**: Expected PASS; ruff limpio.
- [ ] **Step 5: Commit** `feat(backend): ABM de acontecimientos en el panel`.

### Task 4: Lectura para la app

**Files:**
- Modify: `backend/app/services/acontecimientos.py` (agregar `aplicables(pool, ean) -> list[dict]`), `backend/app/api/v1/productos.py` (ruta nueva, `Depends(current_user)` como las vecinas)
- Test: `backend/tests/test_acontecimientos_app.py`

**Interfaces:**
- Produces: `GET /v1/productos/{ean}/acontecimientos` → `list[AcontecimientoApp{fecha: date, texto: str}]` ordenada por fecha asc; sin producto o sin acontecimientos aplicables → `[]` (no 404: el gráfico no debe romperse por un EAN raro).
- SQL de `aplicables`: `select distinct on (a.fecha) a.fecha, a.texto from acontecimientos a where a.activo and (not exists (select 1 from acontecimientos_categorias ac where ac.acontecimiento_id = a.id) or exists (select 1 from acontecimientos_categorias ac join productos_categorias pc on pc.categoria_id = ac.categoria_id join productos_canonicos p on p.id = pc.producto_id where ac.acontecimiento_id = a.id and p.ean = $1)) order by a.fecha, md5(a.id::text || a.fecha::text)`.

- [ ] **Step 1: Tests** con SQL directo para armar datos: `test_global_aplica_a_cualquier_producto`, `test_acotado_no_aplica_a_producto_sin_clasificar` (Review Focus), `test_acotado_aplica_si_comparte_una_categoria` (producto con 2 categorías, el acontecimiento con 1 de ellas), `test_inactivo_no_aplica`, `test_dos_el_mismo_dia_devuelve_uno_y_siempre_el_mismo` (pedir 5 veces, mismo texto; y que la cantidad sea 1), `test_ean_inexistente_devuelve_lista_vacia`, `test_requiere_sesion` (sin token → 401/403 como las demás rutas).
- [ ] **Step 2: Correr** `pytest tests/test_acontecimientos_app.py -v`: Expected FAIL.
- [ ] **Step 3: Implementar** `aplicables` y la ruta con el SQL de Interfaces.
- [ ] **Step 4: Correr** los tres archivos nuevos + `make test` completo: Expected PASS.
- [ ] **Step 5: Commit** `feat(backend): acontecimientos de un producto para la app`.

### Task 5: Script de la categoría de prueba (quesos)

**Files:**
- Create: `backend/app/categoria_quesos.py` (módulo ejecutable como `admin_cli.py`: `python -m app.categoria_quesos [--aplicar]`)
- Modify: `Makefile` (target `categoria-quesos`, con `## descripción`, también en `.PHONY`)
- Test: `backend/tests/test_categoria_quesos.py`

**Interfaces:**
- Produces: `async def asignar(conn: asyncpg.Connection, aplicar: bool) -> tuple[int, int]` → `(candidatos, nuevos)`: productos cuyo `nombre` contiene «queso» (sin distinguir mayúsculas ni acentos: `unaccent` si está instalada; si no, `ilike '%queso%'`) y los que todavía no tienen la categoría «Lácteos y refrigerados» (`nuevos`). Con `aplicar=False` no escribe. Idempotente: segunda corrida → `nuevos == 0`. Si la categoría no existe, error claro (se crea con la migración). Excluye `estado_calidad = 'descartado'`.
- Make: `make categoria-quesos [APLICAR=1]`, simulacro por defecto, mismo patrón que `catalogo-renormalizar`.

- [ ] **Step 1: Tests**: `test_simulacro_cuenta_y_no_escribe`, `test_aplicar_asigna_y_es_idempotente`, `test_no_toca_productos_sin_queso_en_el_nombre`, `test_ignora_descartados` (insertar 3 productos con `insert` directo y limpiar al final).
- [ ] **Step 2: Correr** el test: Expected FAIL (módulo inexistente).
- [ ] **Step 3: Implementar** `asignar` y el `main` con argparse que imprime «N candidatos, M nuevos (simulacro|aplicado)»; agregar el target.
- [ ] **Step 4: Correr** el test: Expected PASS; `make help` lista el target.
- [ ] **Step 5: Commit** `feat(backend): script de la categoría de prueba (quesos)`.

### Task 6: Panel de admin

**Files:**
- Modify: `admin-web/public/index.html`, `admin-web/public/app.js`, `admin-web/public/style.css` (si hace falta)

**Interfaces:**
- Consumes: los endpoints de Tasks 2 y 3 vía `this.api(path, {method, body})` (patrón existente, ver `cargarConfig`).
- Produces: en `TITULOS` la entrada `acontecimientos: "Acontecimientos"`; en la vista `config` una barra de dos pestañas (estado `subconfig: "ajustes" | "parametros"`, patrón de `subcatalogo`).

- [ ] **Step 1: «Configuración» con pestañas** «Ajustes» (todo lo que hoy muestra la vista, sin cambios) y «Parámetros». En «Parámetros», por ahora, el bloque «Categorías»: tabla (nombre editable en línea, cantidad de productos y de acontecimientos, botones Guardar/Borrar), formulario «Nueva categoría», y al tocar la cantidad de productos se despliega la lista (solo lectura, paginada con «Más»). Un texto fijo: «Los parámetros son lo que el sistema necesita para funcionar en este lugar. Acá van a ir también envases, marcas y abreviaturas.» El 409 al borrar se muestra con el mensaje del backend (`this.intentar`).
- [ ] **Step 2: Sección «Acontecimientos»**: tabla por fecha desc (fecha, texto, categorías como chips o «Todas», activo con checkbox que guarda al cambiar, Editar, Borrar), formulario alta/edición (fecha `type=date`, texto con contador de 120, multiselección de categorías cargada de `/admin/categorias`, «Activo»). Sin categorías elegidas se explica: «Global: aplica a todos los productos».
- [ ] **Step 3: Cargar datos** en `cambiarVista` (`acontecimientos` → `cargarAcontecimientos()` y `cargarCategorias()`; `config` → además `cargarCategorias()`).
- [ ] **Step 4: Verificar a mano** (no hay tests automáticos del panel): `make up` si no está, `make admin-web`, entrar con el admin, crear una categoría, un acontecimiento global y uno acotado, editar, desactivar, borrar; probar el 409 de borrar una categoría en uso; leer la consola del navegador sin errores (herramientas del Browser pane).
- [ ] **Step 5: Commit** `feat(admin-web): acontecimientos y categorías (Configuración › Parámetros)`.

### Task 7: App — dibujar los acontecimientos

**Files:**
- Create: `app/lib/domain/acontecimiento.dart`
- Modify: `app/lib/data/price_repository.dart` (método `acontecimientosDelProducto`), `app/lib/app_deps.dart` (campo `loadAcontecimientos`), `app/lib/main.dart:~116` (cablearlo), `app/lib/ui/historial_local_screen.dart`, `app/lib/ui/grafico_precios.dart`
- Test: `app/test/acontecimiento_test.dart`, `app/test/grafico_precios_test.dart`, `app/test/historial_local_screen_test.dart`, `app/test/price_repository_test.dart`

**Interfaces:**
- Produces: `class Acontecimiento { const Acontecimiento({required DateTime fecha, required String texto}); factory Acontecimiento.fromJson(Map<String, dynamic>) }` donde `fecha` es `DateTime(y, m, d)` **local** parseado de `'YYYY-MM-DD'` (no `DateTime.parse` solo, que daría UTC).
- Produces: `Future<List<Acontecimiento>> PriceRepository.acontecimientosDelProducto(String ean)` → `GET /productos/$ean/acontecimientos`.
- Produces: `AppDeps.loadAcontecimientos: Future<List<Acontecimiento>> Function(String ean)`, por defecto `_sinAcontecimientos` (devuelve `const []`).
- `MarcaGrafico` (ya existe: `fecha`, `texto`) se arma desde `Acontecimiento` en la pantalla.

- [ ] **Step 1: Tests que fallan.**
  - `acontecimiento_test.dart`: `fromJson` de `{"fecha":"2026-11-20","texto":"Aumento de combustibles 30%"}` da `DateTime(2026,11,20)` local.
  - `price_repository_test.dart`: el método pide la ruta correcta y parsea la lista.
  - `grafico_precios_test.dart`: `dibuja la marca dentro del rango y no la de afuera` (buscar una `Key('marca-<fecha>')` para cada línea dibujada, ver Step 3), `tocar la línea muestra texto y día en un globo` (`Key('marca-tocada')`), `tocar un punto cercano a la línea gana el punto` (muestra `punto-tocado`, no la marca), `con un solo precio no rompe con marcas`, `texto de 120 caracteres no desborda` (sin excepciones de overflow).
  - `historial_local_screen_test.dart`: `pide los acontecimientos una vez y los pasa al gráfico` (el fake cuenta pedidos; al cambiar de local no se vuelve a pedir), `si falla el pedido de acontecimientos el historial se ve igual`.
- [ ] **Step 2: Correr** `cd app && flutter test test/acontecimiento_test.dart test/grafico_precios_test.dart test/historial_local_screen_test.dart test/price_repository_test.dart`: Expected FAIL.
- [ ] **Step 3: Implementar.**
  - Dominio, repositorio y `AppDeps` (+ `main.dart`) según Interfaces.
  - `GraficoPrecios`: junto a cada marca dentro del rango, un `SizedBox`/`Positioned` transparente con `Key('marca-<yyyy-MM-dd>')` no es necesario: en su lugar el estado guarda `_marcaTocada` (índice) y el globo usa `Key('marca-tocada')`; para las líneas dibujadas exponer `@visibleForTesting` la lista `marcasVisibles` desde el estado, o dibujar un `Positioned` fino de 1 px con la `Key` (elegir lo más simple). Toque: calcular distancia al punto más cercano (ya existente, tope `_alcance`) y distancia horizontal a la línea más cercana (tope 14 px); gana la menor, empate → punto. El globo de marca muestra `'<texto> · dd/MM'`, ancho hasta `c.maxWidth - 16`, `maxLines: 3`, sin desbordar. Línea tenue ya existe (`alpha 0.4`); agregar un marcador (círculo chico) arriba de cada línea.
  - `HistorialLocalScreen`: en `_cargar()` (una vez por producto, no por local) pedir `loadAcontecimientos(_ean)` dentro de un `try` aparte, `catch` → lista vacía; guardar `_marcas` y pasarlas a `GraficoPrecios(precios: historial, marcas: _marcas)`.
- [ ] **Step 4: Correr** los mismos tests y luego `flutter test` completo y `flutter analyze`: Expected PASS / sin issues.
- [ ] **Step 5: Commit** `feat(app): acontecimientos en el gráfico del historial`.

### Task 8: Docs, prueba de punta a punta y PR

**Files:**
- Modify: `docs/01-producto-vision.md` (comportamiento: acontecimientos y categorías, vocabulario), `docs/02-spec-tecnico.md` (sección nueva «Acontecimientos y categorías (corte 23)»: tablas, endpoints, regla de aplicabilidad, uno por día estable), `docs/04-plan-v0.2.md` (corte 23: «hecho, falta probarlo en el celular» + lista de qué probar), `docs/03-problemas-soluciones.md` (solo si surgió algo), `CLAUDE.md` (mencionar `make categoria-quesos` en Comandos y el diseño en la lista de docs), `README.md` si lista comandos.

- [ ] **Step 1: Actualizar los docs** listados; en el plan 0.2, «Qué probar en el celular»: abrir un queso con precios y ver la línea del acontecimiento acotado a «Lácteos y refrigerados»; uno global en cualquier producto; tocar la línea y un punto; un producto no lácteo no muestra el acotado.
- [ ] **Step 2: Correr todo**: `make lint && make test` y `cd app && flutter test && flutter analyze`. Expected: todo en verde.
- [ ] **Step 3: Aplicar la categoría de prueba a la base real del dueño** (solo inserta): primero `make categoria-quesos` (simulacro, anotar el conteo) y después `make categoria-quesos APLICAR=1`. Requiere que la migración esté aplicada en esa base (`make migrate`, que no es destructivo). **No** `supabase db reset`.
- [ ] **Step 4: Cargar un acontecimiento de ejemplo desde el panel** (uno global y uno acotado a «Lácteos y refrigerados», con fechas dentro del rango de los precios de algún queso) para que el dueño los vea al probar; avisarle que son de prueba y que se borran desde el panel.
- [ ] **Step 5: Commit** `doc: acontecimientos (Doc 1, Doc 2, plan 0.2)`; `git push -u origin feat/acontecimientos`; abrir el PR **sin mergear** (`gh pr create`) con descripción en español: qué trae, qué probar en el celular, que afecta backend y APK, y que el dueño lo prueba antes de seguir. Luego `mcp__ccd_pr__get_status` y, si no reporta el PR, `bind_pr`.

---

## Self-review

- **Cobertura del diseño:** meta 1 (ABM) → Tasks 3 y 6; 2 (global/acotado) → 3, 4; 3 (categorías editables, N a N) → 1, 2, 6; 4 (categoría de prueba) → 5, 8; 5 (endpoint + líneas) → 4, 7; 6 (uno por día) → 4. Parámetros como pestaña → 6. Permisos y auditoría → 1, 2, 3. Docs → 8. Asignación en masa queda fuera (corte 25), según el diseño.
- **Nombres consistentes:** `acontecimiento.editar`/`categoria.editar`, `aplicables`, `loadAcontecimientos`, `acontecimientosDelProducto`, `Acontecimiento`, `MarcaGrafico` se usan igual en todas las tareas.
- **Proporción:** los pasos dan firmas, formas de respuesta y nombres de tests; los cuerpos los escribe quien implementa.
