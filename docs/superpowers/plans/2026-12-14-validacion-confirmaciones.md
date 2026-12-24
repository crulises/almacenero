# Confirmaciones de precios — plan

**Spec:** `docs/superpowers/specs/2026-12-13-validacion-colaborativa-design.md`. TDD, un commit por tarea,
revisión final con contexto fresco, PR a `main` sin mergear.

## Decisiones de implementación

- `backend/app/services/confirmaciones.py`: `estado_por_local(conn, producto_id, local_ids, usuario_id)`
  (la racha: precio vigente, quién la abrió, N, `es_mio`, `ya_voto`) y
  `anotar(conn, estado, votante, resultado)` (voto en `validaciones` + karma de quien abrió).
  Orden de «vigente», igual en todos lados: `fecha desc, created_at desc, id desc`.
- Para no trabarse (deadlock) al pagarle karma a otra persona: se bloquean las dos filas de `usuarios`
  en orden de id antes del lock por EAN.
- El tope diario cuenta los votos `ok` de las últimas 24 h (no hay columna de karma, sin migración).
- App: `PrecioVigente` suma `precioId`, `confirmaciones`, `esMio`, `yaVoto`; deps `confirmarPrecio` y
  `corregirPrecio`; los botones van debajo de la fila.

## Tareas

1. Ficha: `precios/vigentes` devuelve `precio_id`, `confirmaciones`, `es_mio`, `ya_voto`
   (`backend/tests/test_confirmaciones.py`).
2. `POST /v1/precios/{id}/confirmar`, `corrige_precio_id`, voto en «sigue igual», karma, tope y ajustes del
   panel.
3. App: línea «Confirmado por N», «¿Está bien? Sí / No», aviso de precio cambiado
   (`app/test/product_confirmar_test.dart`).
4. Docs (Doc 1, Doc 2, `docs/04`, `CLAUDE.md`), `make lint` y las dos suites.
