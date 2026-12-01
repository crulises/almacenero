# Corte 26 — Parámetros editables (diseño)

Release 0.2.x. Decidido con el dueño el 2026-11-30: **la base es la fuente de verdad** y los archivos de
`etl/comun/datos/` se borran; lo que tenían pasa a ser la carga inicial (migración SQL).

## Para qué
Los diccionarios del normalizador (envases, marcas, abreviaturas…) se editaban a mano en archivos y se
desplegaban. Hay que poder corregirlos desde el panel (Configuración › Parámetros) cuando el catálogo muestra un
problema, sin tocar código (norte: base confiable, problemas visibles y corregibles).

## Objetivos
1. Tablas en Postgres para: **envases** (tipo canónico + códigos/sinónimos), **marcas** (alias → marca),
   **marcas prioritarias** y **abreviaturas** (una sola tabla, ver abajo). Cargadas por la migración con
   exactamente el contenido de los archivos (el normalizador produce lo mismo que antes).
2. El normalizador usa esas tablas; los archivos se eliminan.
3. ABM en el panel con pestañas; envases como lista en los formularios de presentación; las marcas sugieren al
   escribir en el alta y la corrección.
4. Visibilidad: el panel avisa cuando hubo cambios de parámetros que **todavía no se aplicaron al catálogo**
   (hay que correr «Renormalizar»).
5. Un **componente de pestañas** único en el panel (adelanto del corte 27), usado por Catálogo, Configuración y
   Parámetros.

## No objetivos
- No se reescribe el catálogo solo al editar un parámetro: se aplica con el ETL «catálogo_renormalizar»
  (simulacro primero). No se sube `NORMALIZADOR_VERSION` (cambia el dato, no la receta).
- La app Flutter no se toca (no hay interruptor en `config`).
- No se hace intercambio de parámetros entre instalaciones (otro corte si hace falta); el respaldo propio
  (`make db-dump`) los incluye.
- No se fuerza la lista de envases en los formularios: `presentacion` sigue siendo texto (puede haber valores
  viejos); la lista es una ayuda (`datalist`).

## Decisiones (llamadas mías marcadas con ✎)
- **Abreviaturas, ambiguas y contexto en una tabla** `abreviaturas(token, expansion, contexto)`:
  `expansion` vacía = **ambigua** (no se expande; 2 o más dejan el motivo `abreviado`); `contexto` vacío =
  inequívoca; con `contexto` solo se expande si el nombre trae esas palabras. ✎ Es lo que el dato ya decía y se
  edita en un solo lugar. `token` es único.
- **Envases**: `tipos_envase(nombre)` + `envases_codigos(codigo, tipo_envase_id, en_nombre 0|1|2)` (misma semántica
  del CSV). Se precarga también con los valores reales de `productos_canonicos.presentacion` (sin duplicar).
- **Marcas**: `marcas_alias(clave, alias, marca)`; `clave` = `etl.comun.parametros.clave(alias)` (única), la
  calcula el backend. `marcas_prioritarias(marca)`.
- **El normalizador sigue siendo determinista** pero ya no lee archivos: usa un `Parametros` inmutable que se fija
  con `fijar_parametros()`. El ETL lo carga de la base al conectarse (`conectar()`), así cada corrida del worker
  toma los valores vigentes. ✎ Sin parámetros cargados, `normalizar` falla con un error claro (no normaliza mal en
  silencio). Los tests de ETL crean una base descartable con las migraciones y cargan de ahí (no usan la de
  desarrollo, así editar parámetros ahí no rompe tests).
- **Permiso** `parametros.editar` (solo admin). Cada cambio deja un registro en `auditoria_admin` (entidad
  `parametro`). ✎ Cada alta/cambio/baja actualiza `parametros_estado.modificado_en`.
- **«Hay cambios sin aplicar»**: `modificado_en` > terminado_en de la última ejecución `ok` de
  `catalogo_renormalizar` con `aplicar = true`. El panel lo muestra con un acceso a la sección ETL.
- ✎ `GET /v1/admin/catalogo/marcas` (autocompletado) suma las marcas canónicas de los parámetros a las de los
  productos; los formularios de alta, corrección y ficha lo usan.
- API (`/v1/admin/parametros`): `envases` (tipos y códigos), `marcas` (con búsqueda y paginado: son ~1 650),
  `marcas-prioritarias`, `abreviaturas` (filtros por tipo), `estado`; más `GET /v1/admin/catalogo/envases`
  (lista para los formularios, permiso `catalogo.editar`).

## Pruebas
Backend (pytest, Postgres real): ABM de cada parámetro, unicidad, validaciones, permisos, auditoría,
`estado`. ETL: el normalizador con los parámetros de la migración da los mismos resultados que antes (los tests
existentes del Doc 7 pasan sin cambios) y respeta un parámetro cambiado; `fijar_parametros` obligatorio.
Panel: a mano en el navegador. Lint limpio.
