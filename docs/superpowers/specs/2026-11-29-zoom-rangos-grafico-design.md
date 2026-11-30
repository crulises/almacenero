# Corte 24 — Zoom y rangos del gráfico (diseño corto)

Release 0.2.x, **solo app** (el historial del local ya llega completo a la app; no se toca el backend).

## Intención

Con años de precios el gráfico del historial por local (corte 22/23) se vuelve inentendible. El dueño
quiere ver todo por defecto, poder acotar el rango, hacer zoom y, cuando le sirva, ver promedios en vez
de precios sueltos. **Decide la persona, no el sistema**: la app nunca cambia sola entre precios y
promedios.

## Qué se ve

Arriba del gráfico, dos controles independientes y una línea que dice qué se está mostrando:

- **Rango** (fichas): `Semana · Mes · Año · Todo`. Por defecto **Todo** (como hoy). Semana/Mes/Año se
  cuentan hacia atrás desde hoy (7 días, 1 mes, 1 año calendario); Todo va del primer precio al último.
- **Ver** (fichas): `Precios · Por mes · Por año`. Por defecto **Precios** (cada precio cargado, como hoy).
  «Por mes» / «Por año» reemplazan los puntos por **un punto por período**.
- **Zoom** con pellizco y desplazamiento horizontal sobre la ventana actual. Tocar una ficha de rango
  reinicia el zoom. El eje vertical se reajusta a lo que se ve (siempre lineal).
- **Leyenda siempre visible** (principio 4: mostrar el límite de lo que se sabe), p. ej.
  «Precios sueltos · 3 entre 31/10 y 29/11» o «Promedio simple por mes · 212 precios».
- Al tocar un punto-promedio: período, promedio, cuántos precios entran, mínimo y máximo.
  Al tocar un precio suelto: igual que hoy.
- **Acontecimientos**: solo se dibujan las marcas dentro de la ventana visible; tocarlas funciona igual.
- Ventana sin precios (p. ej. «Semana» y el último precio es de hace 3 meses): no se muestra un gráfico
  vacío sino «Sin precios en este rango. Último: $X el dd/mm».

## Interruptores (pedido posterior del dueño)

Dos claves de `config`, apagadas por defecto y editables en el panel: `grafico_zoom_activo` (fichas de
Rango y zoom) y `grafico_promedios_activo` (fichas «Ver»). Con ambas apagadas el gráfico es el de antes. La
app las lee de `/config` al abrir el historial; sin red quedan apagadas. Datos de prueba: `make demo-historial`.

## Reglas del promedio (mi llamado)

- Promedio **simple** de los precios cargados dentro del período (mes calendario local / año calendario
  local), no ponderado por tiempo: no se inventa cuánto «duró» cada precio. La leyenda dice «promedio simple».
- Un período sin precios **no tiene punto** (no se interpola ni se rellena); la línea une los períodos
  que sí tienen datos. Un período con un solo precio se marca con su cantidad (1 precio).
- Los períodos de los bordes de la ventana se promedian solo con los precios que caen dentro de la ventana.
- Con zoom, el pellizco acota la ventana pero **no cambia** Precios/Por mes/Por año.

## Approaches

1. **Ventana sobre el eje + modo de agregación elegible (elegida).** Ventana (rango + zoom) y modo
   (precios/mes/año) son dos estados independientes del gráfico; el cálculo vive en una función pura
   testeable. Cambios acotados a `grafico_precios.dart` y un módulo de dominio.
2. Agregar por período en el backend: descartada, el historial ya está en la app y sumaría un endpoint
   sin ganar nada.
3. Que la app elija sola precios o promedios según el largo del rango: descartada por el dueño
   (la decisión es de la persona).

## Fuera de este corte / no objetivos

Clasificación (25), parámetros (26), pulido del panel (27), validación colaborativa. Sin promedios
ponderados, medianas ni otros indicadores. Sin persistir la elección entre sesiones (a decidir si molesta).

## Tests

Unit: ventana por rango, agrupación por mes/año (bordes, períodos vacíos, zona local), ventana sin
precios. Widget: fichas cambian leyenda y puntos, marcas fuera de ventana no se dibujan, toque en
promedio muestra cantidad/mín/máx, zoom por gesto. `flutter analyze` limpio. Docs: Doc 1, `docs/04-plan-v0.2.md`.

## A cargo del implementador

Cómo se reparte la altura del tab (hoy fija en `_altoTabs`) para las dos filas de fichas, estilo de las
fichas (consistente con `_SelectorTabs`), límites del zoom (mínimo ~7 días de ventana).
