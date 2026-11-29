# Acontecimientos en el gráfico (corte 23) — diseño

Fecha: 2026-11-28. Estado: **aprobado por el dueño el 2026-11-28, con los ajustes de abajo**. Release 0.2.x
(`docs/04-plan-v0.2.md`). Se apoya en el corte 22 (`2026-11-26-historial-por-local-design.md`).

## Intención y por qué
Quien mira cómo se movió un precio tiene que poder ver **qué pasó en el mundo** que puede explicarlo
(«Aumento de combustibles 30%»). Es transparencia, no causalidad: la app dibuja el hecho en su fecha y
no afirma que sea la causa. Mostrar un hecho que no aplica al producto (leche escasa sobre la yerba)
sería sugerir una causa falsa; por eso los acontecimientos se pueden **acotar por categoría**.

## Vocabulario (decidido con el dueño)
- **Acontecimiento**, no «hito»: «hito» suena a logro; esto es un hecho neutro, a veces malo (suba,
  escasez). «Evento» está tomado (`eventos` = telemetría de la app, corte 19).
- **Categoría = rubro**: un solo concepto, sinónimos. En pantalla se dice «Categoría». Plana (sin árbol)
  por ahora: «Combustibles», «Lácteos»…

## Metas
1. Tabla `acontecimientos` (fecha, texto, activo), con **alta/edición/baja desde el panel de admin**.
2. **Global por defecto**; acotable a una o varias categorías.
3. **Categorías editables** (ABM en el panel) y un producto puede tener **varias** (muchos a muchos).
4. Una **categoría de prueba** («Lácteos y refrigerados») asignada a los quesos que ya hay en el catálogo, para
   poder ver un acontecimiento acotado funcionando de punta a punta.
5. Endpoint de lectura para la app y **líneas verticales** en el gráfico del historial por local (el
   lugar ya existe: `MarcaGrafico`, hoy con lista vacía).
6. Dos acontecimientos el mismo día aplicables al mismo producto: **se muestra uno solo**.

## No metas (cortes aparte, ver `docs/04-plan-v0.2.md`)
- **Asignar productos a una categoría en masa** (decidido: va al corte 25, con la clasificación).
- Categoría al dar de alta un producto (moderador) y el «incompleto» por falta de categoría → **corte 25**.
- Zoom y rangos del gráfico → **corte 24**. Envases, marcas y demás parámetros editables → **corte 26**.
- Árbol de categorías, categorías sugeridas automáticamente, clasificación por ETL.
- Que los usuarios propongan acontecimientos (solo admin).

## Antimetas
Que un acontecimiento sugiera una causa que no corresponde. Que borrar una categoría convierta en
global, sin aviso, un acontecimiento que era acotado.

## Regla de aplicabilidad (decidida con el dueño)
Un acontecimiento le toca a un producto si: está **activo** y (**no tiene categorías**, o **comparte al
menos una** con el producto). Un acontecimiento acotado **no se muestra en productos sin
clasificar**: hoy ninguno está clasificado, así que los acotados se guardan pero no se ven hasta que
haya clasificación.

## Aproximaciones
1. **`categorias text[]` dentro de `acontecimientos`.** Rápido, pero no hay entidad editable, ni
   producto→categoría, ni asignación en masa: es exactamente lo que el dueño quiere tener. Descartada.
2. **Tablas completas ahora: `categorias`, `productos_categorias`, `acontecimientos_categorias`** (elegida).
   Un poco más de migración, pero el modelo queda bien para los cortes 24 y siguientes y la regla de
   aplicabilidad es un join directo.
3. **Solo acontecimientos globales en el 23 y categorías después.** El menor cambio, pero el dueño
   quiere acotar, y entonces se rehace el modelo.

## Diseño técnico
**Migración** `supabase/migrations/2026120500000?_acontecimientos.sql` (SQL plano):
- `categorias(id uuid pk, nombre text not null check (length 1..60), creado_en)` + índice único sobre
  `lower(nombre)`.
- `productos_categorias(producto_id → productos_canonicos, categoria_id → categorias, pk compuesta)`,
  `on delete cascade` por ambos lados.
- `acontecimientos(id, fecha date not null, texto text not null check (length 1..120), activo bool default
  true, creado_por → usuarios, creado_en, actualizado_en)`. `fecha` es el **día calendario local** (se
  dibuja a medianoche local de ese día; Doc 2, «Tiempo y zona horaria»); no es un instante.
- `acontecimientos_categorias(acontecimiento_id → acontecimientos on delete cascade, categoria_id →
  categorias on delete restrict, pk compuesta)`. `restrict` + 409 en el endpoint: no se borra una
  categoría que acota acontecimientos (antimeta).

**Permisos** (`permisos.py`, solo admin): `acontecimiento.editar`, `categoria.editar` (incluye asignar).
Todas las altas/ediciones/bajas dejan rastro en `auditoria_admin` (como el resto del panel).

**Backend:** `backend/app/services/acontecimientos.py` (lógica) y rutas:
- Panel (`/v1/admin`): `GET/POST /acontecimientos`, `PATCH/DELETE /acontecimientos/{id}`;
  `GET/POST /categorias`, `PATCH/DELETE /categorias/{id}`; `GET /categorias/{id}/productos`,
  `POST /categorias/{id}/productos` (`{eans: [...]}` y/o «todos los que cumplan este filtro del
  catálogo»), `DELETE /categorias/{id}/productos/{ean}`. EAN inexistente: se informa en la respuesta,
  no rompe el resto.
- App: `GET /v1/productos/{ean}/acontecimientos` → `[{fecha, texto}]` aplicables (regla de arriba),
  **como mucho uno por día**. El «uno al azar» lo elige el servidor de forma **estable por día**
  (hash de `id` + fecha), no al azar en cada pedido: así la línea no cambia de texto cada vez que se
  abre el gráfico. *(Mi llamada; el dueño dijo «al azar».)*

**Panel (`admin-web/`):** dos lugares.
- **Acontecimientos**: sección propia (es contenido editorial, no un parámetro): lista por fecha,
  alta/edición, activar/desactivar, selector de categorías.
- **Configuración › Parámetros** (decidido con el dueño: *parámetros* = metadata que el sistema necesita para
  funcionar en un lugar concreto: categorías, envases, marcas, abreviaturas, ambiguas…). La vista «Configuración»
  pasa a tener dos pestañas, «Ajustes» (lo de hoy) y «Parámetros». **Acá entra solo «Categorías»** (ABM: crear,
  renombrar, borrar, con cuántos productos y acontecimientos tiene); el resto de los parámetros llegan en el
  corte 26 y se acomodan en el mismo lugar.
- Sin asignación en masa acá: se ve la lista de productos de una categoría (solo lectura, paginada).

**Categoría de prueba:** migración que crea «Lácteos y refrigerados» y un **script idempotente**
(`make categoria-quesos [APLICAR=1]`, simulacro por defecto) que le asigna los productos cuyo nombre contiene
«queso» y reporta cuántos. Se corre sobre la base local del dueño (solo inserta; no borra ni modifica nada)
y queda en la base. Es una **prueba, no la clasificación**: se revisa en el corte 25.

**App:** `AcontecimientoRepository` (+ modelo), `historial_local_screen` los pide una vez por producto
y los pasa como `marcas` al gráfico, filtrados al rango de fechas del gráfico. Línea vertical fina y
tenue (no compite con la de precio) con un marcador arriba; **al tocarla (o tocar cerca) se muestra el
texto y el día**, en el mismo lugar donde hoy se muestra el precio de un punto tocado. Sin
acontecimientos, el gráfico queda como hoy. Un error de red al pedirlos no rompe el historial: se dibuja sin
líneas.

**Tests:** pytest contra Postgres real (aplicabilidad: global, acotado sin clasificar, acotado con
coincidencia, inactivo, uno por día estable, 409 al borrar categoría en uso, permisos, auditoría,
asignación en masa con EAN inexistente); Flutter: parseo, y el gráfico con marcas (línea dibujada, toque
muestra texto, marca fuera del rango no se dibuja).

**Docs:** Doc 1 (comportamiento y vocabulario), Doc 2 (tablas, endpoints, regla), `docs/04-plan-v0.2.md`
(cortes 23, 24, 25 con detalle), `docs/09` si la clasificación entra en el intercambio (se anota para el
24, no se toca acá).

## Lo que queda a criterio del implementador
Colores y grosor de la línea; formato del texto del acontecimiento al tocarlo; paginación del listado de
productos de una categoría; textos de error del panel.

## Preguntas para el dueño
Ninguna abierta. Resueltas: el texto se ve **al tocar la línea** (siempre visible taparía los puntos de
precio); la asignación en masa va al corte 25 y en el 23 solo se siembran los quesos.
