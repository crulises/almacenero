# Corte 25 — Clasificación del catálogo (diseño)

Release 0.2.x. Decidido con el dueño el 2026-11-30. Corto a propósito: es una extensión del corte 23
(categorías planas, `productos_categorias` muchos a muchos).

## Para qué

Hoy ningún producto tiene categoría, así que los acontecimientos acotados (corte 23) no se ven en ningún
lado. Hay que poder clasificar un catálogo de >100 000 productos sin ir de a uno, y ver qué falta
clasificar (norte permanente: base confiable, problemas visibles).

## Objetivos

1. **Asignar y quitar en masa** desde el panel (Catálogo › categoría › «Asignar productos»).
2. **Categoría opcional al dar de alta**: el admin la carga directo; el moderador la **sugiere**.
3. **Motivo `sin_categoria`** visible y filtrable en el panel.
4. Retirar la categoría de prueba del 23 (el script de quesos), dejando la categoría «Lácteos».

## No objetivos / anti-objetivos

- **No** cambia `estado_calidad`, el puntaje ni lo que muestra la app (hoy nadie tiene categoría: entrar al
  puntaje bajaría de golpe todo el catálogo). No hay cambio visible en la app → **no hace falta interruptor**
  en `config`.
- Sin jerarquía de categorías (siguen planas), sin proveedor ni rango de precios (no existen en el catálogo).
- No toca el formato de intercambio (ver «Intercambio»).
- Fuera del corte: parámetros editables (26), pulido del panel (27), validación colaborativa.

## Decisiones

### `sin_categoria` se calcula, no se guarda
`not exists (select 1 from productos_categorias pc where pc.producto_id = p.id)`. Nunca queda desactualizado
ni lo pisa el ETL/normalizador. Se muestra como un motivo más junto a `calidad_motivos` (lista y ficha),
cuenta en el tablero de calidad (`por_motivo`, calculado aparte) y filtra con `motivo=sin_categoria` en
`GET /v1/admin/productos` (caso especial en el backend, no `= any(calidad_motivos)`).
Alternativa descartada: guardarlo en `calidad_motivos` → exige sincronizarlo en cada alta/baja de categoría
y que el ETL no lo pise.

### Asignación en masa (admin, permiso `categoria.editar`)
`POST /v1/admin/categorias/{id}/asignar` y `POST /v1/admin/categorias/{id}/quitar`, mismo cuerpo, dos modos (los EANs pegados y los marcados a mano
son lo mismo: una lista de EANs):

| modo | cuerpo | efecto |
|---|---|---|
| `eans` | `{eans: [...]}` (tope 5 000) | EANs pegados (Excel) o marcados a mano |
| `query` | `{filtros: {...}, excluir_eans: [...]}` | «todos los resultados» del filtro, menos los desmarcados |

- Los filtros son **los mismos que la lista de productos** (`q`, `origen`, `estado`, `motivo`, marca,
  `con_conflictos`, más `sin_categoria` y `sin_esta_categoria`): se extraen a una función común, así lo que
  se ve y lo que se asigna no difieren. **Los descartados entran por defecto** (se ocultan con el filtro de
  estado).
- Asignar: `insert … select … on conflict do nothing` (idempotente, **aditivo**: no toca las otras categorías).
  Quitar: `delete … where categoria_id = $1 and producto_id in (…)`.
- Respuesta: `{afectados, ya_estaban|no_estaban, no_encontrados: [eans]}` (este último solo en `eans`).
  Si el catálogo cambió entre ver y confirmar, vale el número real.
- **Un solo registro de auditoría por operación** (`categoria.asignar_masa` / `categoria.quitar_masa`): categoría,
  modo, cantidad, filtros; no una fila por producto.
- Un tope de seguridad por operación en modo `query` no hace falta (es un insert/delete por SQL);
  la UI pide confirmación mostrando la cantidad exacta.

### UI (Alpine, una sola pantalla dentro de la pestaña de categorías)
Estado mínimo: `items` (página de 50), `seleccion` ids marcados, `todosLosQueCoinciden` (bool),
`excluidos`, filtros y `total`. Nada de los 100 000 en el cliente. Buscador con debounce, filtros (estado,
motivo, origen, marca, «solo sin categoría», «excluir los ya en esta categoría»), botón «Pegar lista de EANs»,
tabla con checkbox, imagen, EAN, nombre y categorías actuales; insignia «Ya en esta categoría»; banner
«Los 50 de esta página están seleccionados. [Seleccionar los X que coinciden]»; barra inferior con el conteo
exacto, «Limpiar» y «Asignar a X» / «Quitar de X». Cambiar un filtro limpia la selección.
La lista necesita devolver las categorías de cada producto y `ya_en_categoria` (se agrega al endpoint de lista
con un parámetro opcional `categoria_id`, sin romper lo existente).

### Categoría al dar de alta / sugerir
- **Admin**: `POST /v1/admin/productos` acepta `categoria_ids` (opcional); se asignan en la misma transacción.
- **Moderador**: `POST /v1/catalogo/sugerencias` acepta `categoria_ids`. Se guardan en una **columna propia**
  `sugerencias_catalogo.categoria_ids uuid[]` (no dentro de `cambios`: ese JSON se trata como columnas del
  producto). Sirve para un alta y para sugerir categoría de un producto existente (una sugerencia puede ser
  solo categorías). La comparación «ya es lo que dice el catálogo» las considera.
- Al **aprobar**: se agregan (aditivo) con la misma auditoría; si una categoría ya no existe, se ignora y se
  avisa en la nota. La cola del panel las muestra por nombre.
- Es opcional siempre.

### Intercambio (`docs/09`)
**No cambia el formato en este corte.** `docs/09` aclara que `catalogo_curado_v*` **no lleva categorías**
(son por instalación, con ids propios). El respaldo propio (`make db-dump`) sí las incluye.
**Pendiente obligatorio antes de cerrar el release 0.2.x:** un `categorias_intercambio_v1` (EAN + nombre de
categoría, parecido a `locales_intercambio_v1`) con export/import, reglas de convergencia, hash y tests.
Queda anotado en `docs/04-plan-v0.2.md`, `docs/10-roadmap.md` y `docs/09`.

### Categoría de prueba del 23
La categoría «Lácteos» (migración) se queda. Se borran `backend/app/categoria_quesos.py`, su test y el
target `make categoria-quesos` (se reemplaza por «buscar “queso” → asignar todos los resultados»);
se actualiza lo que los mencione (CLAUDE.md, docs).

## Pruebas
Backend (pytest con Postgres real): los tres modos de asignar y quitar, idempotencia, aditividad,
exclusiones, EANs inexistentes, descartados incluidos, filtro `sin_categoria` y tablero, alta con categorías,
sugerencia con categorías (crear/aprobar/categoría borrada), permisos, auditoría única. Lint limpio.
Panel: sin framework de tests; se verifica a mano con datos de `make demo-historial` y en el navegador.
La app Flutter **no se toca**.

## Lo que queda al implementador
Nombres exactos de campos de la API, tope de EANs (5 000 propuesto), textos del panel.
