# Clasificación del catálogo (corte 25) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox syntax.

**Goal:** Clasificar el catálogo en masa desde el panel, categoría opcional al alta/sugerencia y motivo calculado `sin_categoria`.

**Architecture:** Servicio nuevo `services/clasificacion.py` (asignar/quitar en masa por EANs o por filtro); los filtros de `GET /v1/admin/productos` se extraen a `filtros_productos()` en `api/v1/admin/catalogo.py` y los reutiliza la masa. `sin_categoria` se calcula con `not exists`. Sugerencias llevan `categoria_ids uuid[]`.

**Tech Stack:** FastAPI + asyncpg, Postgres (migración SQL plana), pytest contra Postgres real, panel Alpine (admin-web/public/index.html).

**Spec:** `docs/superpowers/specs/2026-11-30-clasificacion-catalogo-design.md`

## Global Constraints

- Lógica de negocio en backend; integridad en Postgres. La app Flutter no se toca; no cambia `estado_calidad`.
- Rama `feat/clasificacion-catalogo`; PR sin mergear.
- Tope de EANs por pedido: 5 000.

## Review Focus

- Filtro `query` sin ningún filtro (todo el catálogo): funciona y no se cuelga (un solo insert por SQL).
- EAN repetido o con espacios en la lista pegada: se limpia y deduplica.
- Categoría borrada entre que se sugiere y se aprueba: se ignora y se avisa en la nota.
- Quitar de una categoría a productos que no la tenían: `afectados = 0`, sin error.
- Producto descartado: entra en asignar por defecto.

### Task 1: Migración + sin_categoria en lista y tablero
**Files:** Create `supabase/migrations/20261206000001_clasificacion.sql`; Modify `backend/app/api/v1/admin/catalogo.py`; Test `backend/tests/test_clasificacion.py`
- [ ] Migración: `alter table sugerencias_catalogo add column categoria_ids uuid[] not null default '{}'`.
- [ ] Tests: `motivo=sin_categoria` filtra a los sin categoría; el tablero `por_motivo` incluye `sin_categoria`; `ProductoAdminOut` trae `categorias` y `sin_categoria`; con `categoria_id` trae `ya_en_categoria`; `estado_calidad` no cambia.
- [ ] Implementar `filtros_productos(...) -> Consulta` (extraído de `listar_productos`, + `sin_categoria: bool`, `sin_esta_categoria: UUID`, `marca`), reutilizado por la lista.
- [ ] `make migrate`; correr tests; commit.

### Task 2: Asignar / quitar en masa
**Files:** Create `backend/app/services/clasificacion.py`; Modify `backend/app/api/v1/admin/categorias.py`; Test `backend/tests/test_clasificacion.py`
- [ ] Tests: modo `eans` (asigna, idempotente, `no_encontrados`, tope 5 000 → 422, limpia/dedupe), modo `query` (+ `excluir_eans`, incluye descartados, sin filtros = todo), aditividad, quitar, auditoría única, 403 a usuario común, 404 categoría.
- [ ] `async def asignar(pool, admin_id, categoria_id, cuerpo, quitar: bool) -> dict` → `{afectados, ya_estaban|no_estaban, no_encontrados}`.
- [ ] Endpoints `POST /categorias/{id}/asignar` y `/quitar`, permiso `categoria.editar`.
- [ ] Commit.

### Task 3: Categorías al alta y a la sugerencia
**Files:** Modify `catalogo.py` (admin), `api/v1/sugerencias.py`, `api/v1/admin/sugerencias.py`, `services/categorias.py`; Test `backend/tests/test_clasificacion.py`
- [ ] Tests: alta admin con `categoria_ids`; sugerencia con `categoria_ids` (alta y corrección solo de categorías); aprobar agrega aditivo; categoría borrada se ignora y queda en la nota; categoría inexistente al sugerir → 422.
- [ ] `categorias.agregar_a_producto(conn, admin_id, producto_id, ids) -> list[str]` (aditivo, audita).
- [ ] La salida de sugerencias (usuario y admin) incluye `categorias: [{id, nombre}]`.
- [ ] Commit.

### Task 4: Retirar la categoría de prueba
- [ ] Borrar `backend/app/categoria_quesos.py`, `backend/tests/test_categoria_quesos.py`, target `categoria-quesos` del Makefile (`.PHONY` y regla); limpiar menciones en CLAUDE.md y docs.
- [ ] `make lint` y `make test`; commit.

### Task 5: Panel
**Files:** Modify `admin-web/public/index.html`
- [ ] Pantalla «Asignar productos» en la pestaña de categorías (estado mínimo, banner, barra inferior, pegar EANs, quitar), motivo `sin_categoria` en lista/ficha/tablero, categorías en el alta y en la cola de sugerencias.
- [ ] Probar en el navegador con datos de `make demo-historial`; commit.

### Task 6: Docs
- [ ] Doc 1, Doc 2, `docs/04-plan-v0.2.md` (corte 25 hecho + pendiente `categorias_intercambio_v1` antes de cerrar 0.2.x), `docs/10-roadmap.md`, `docs/09` (aclaración), CLAUDE.md. Commit, PR sin mergear.
