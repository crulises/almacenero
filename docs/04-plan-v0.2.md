# Plan 0.2 — confianza y frescura

Estado: **planificado** (2026-11-25); los cortes se definen al arrancar el release con el dueño (empiezan en
el corte 21). Parte del 0.1.x cerrado (`docs/04-plan-v0.1.md`, corte 20). Ante una duda de
comportamiento gana el Doc 1; ante una duda técnica, el Doc 2. Principios en `docs/10-roadmap.md`.

## Objetivo

Que el dato se pueda **creer**. Con pocos usuarios la frescura no está garantizada (la preocupación del
dueño): hay que **dirigir** las cargas hacia lo que falta y hacia lo viejo, dar a cada persona una
identidad recuperable, y que otros puedan confirmar un precio. Y empezar a dar una guía útil con lo que
ya se sabe (la línea de ahorro en la ficha).

## Alcance (propuesto)

| # | Parte | Qué trae | Depende de |
|---|-------|----------|-----------|
| A | **Cuentas ligables** | Ligar la cuenta anónima a **email y Google**, para recuperarla tras reinstalar o en otro celular y para abrir sesión con otra cuenta. Hoy «Otras cuentas en el mismo dispositivo» (panel) son cuentas anónimas huérfanas: no hay forma de volver a ellas. OAuth hoy está «cableado y apagado» (Doc 1, «Identidad»). | — |
| B | **Precios por refrescar** (hecha, corte 28: falta probarla en el celular) | Lista, para el local donde estás, de los productos con precio viejo (más de N días) o sin precio, **priorizada por lo que más se consulta** (`eventos`, corte 19b). Refrescar vale más karma que cargar algo fresco. | 19b |
| C | **Validación colaborativa y cola** | Una persona confirma o desmiente el precio que cargó otra; la cola de validación; la tarjeta «precios validados» del dashboard (hoy en 0). Afecta al karma. Incluye el **aviso por desvío** (abajo). | A |
| D | **Línea de ahorro en la ficha** | «Ahorrás 12% yendo a X». Solo con mínimos de datos, frescura y descontando la distancia. **No acumula nada.** | C (confianza del dato) |

| 22 | **Historial de precios por local** | Pantalla desde la ficha: el precio de un producto en un local (el más cercano, cambiable) con gráfico lineal, mapa «Vos»/«Local» y variación contra el precio anterior. Transparencia: ver si un descuento es real. | — |
| 23 | **Acontecimientos en el gráfico** | Marcas manuales («Aumento de combustibles 30%») cargadas desde el panel de admin y dibujadas como líneas verticales. Globales por defecto, acotables por categoría; uno por día. Incluye las **categorías** (ABM en el panel y asignarlas **producto por producto** desde su ficha; la asignación en masa es el corte 25). | 22 |
| 24 | **Zoom y rangos del gráfico** | Elegir el período del historial (última semana, mes, año, todo), hacer zoom y ver un promedio por mes/año cuando hay años de datos. Solo app. | 22 |
| 25 | **Clasificación del catálogo** (hecho) | Asignar productos a categorías **en masa**, categoría al dar de alta/sugerir (opcional), motivo «sin categoría» en la calidad y filtros del panel. | 23 |
| 26 | **Parámetros editables** (hecho) | Configuración › Parámetros: envases (normalizados), marcas, abreviaturas (+ contexto) y ambiguas pasan de archivos a tablas editables desde el panel (la base es la fuente de verdad; los archivos se borraron). Incluye el **componente de pestañas**. | 23 |
| 27 | **Pulido del panel de admin** | Un componente de pestañas reutilizable (hoy cada subvista copia a mano botones + `x-show`), jerarquía visual y flujos más claros para quien administra. El componente de pestañas ya quedó hecho en el corte 26; queda el resto del pulido. | 23 |

Orden sugerido: A → B → C → D (22 y 23 son independientes de ese orden) (A habilita la identidad que C necesita; D usa lo validado).

## Corte 22: historial por local (hecho, falta probarlo en el celular)

Diseño: `docs/superpowers/specs/2026-11-26-historial-por-local-design.md`; plan:
`docs/superpowers/plans/2026-11-26-historial-por-local.md`. Detalle técnico en el Doc 2.

**Qué probar en el celular:**
1. Entrar a un producto con precios y tocar «Ver historial por local» (está encima de «Cargar precio»).
2. Se abre en **Gráfico**: línea con el precio en el tiempo; **Mapa**: «Local» y «Vos».
3. El título es el local más cercano con su distancia; tocarlo para cambiar de local (ordenados por
   distancia; los que no tienen precios dicen «sin precios»).
4. Debajo, «Historial de precios»: una línea por precio (precio en negrita, fecha en gris) y a la derecha
   flecha ↑/↓ con el porcentaje contra el anterior. Con espacio, la lista se desplaza sola y el
   gráfico/mapa queda fijo. Tocar un punto del gráfico muestra su precio y día.
5. Elegir un local sin precios: mensaje, «Ir al inicio» y «Escanear».
6. «Escanear otro» (arriba a la derecha) y, con el GPS apagado, que igual cargue (sin distancia ni «Vos»).

## Cortes 23 a 26: acontecimientos, rangos, clasificación y parámetros (2026-11-28)

Diseño del 23: `docs/superpowers/specs/2026-11-28-acontecimientos-design.md`. Vocabulario decidido con el
dueño: **acontecimiento** (no «hito») y **categoría = rubro** (un solo concepto, plano).

**Corte 23 — Acontecimientos (hecho, falta probarlo en el celular).** Tablas `categorias`, `productos_categorias` (muchos a muchos),
`acontecimientos` y `acontecimientos_categorias`. Un acontecimiento sin categorías es global; acotado, solo
le toca a productos que comparten una categoría, así que **hoy los acotados no se ven en ningún producto**
(nadie está clasificado). ABM de ambos en el panel, asignación de productos a una categoría **producto por producto** desde su ficha,
endpoint `GET /v1/productos/{ean}/acontecimientos` y líneas verticales en el gráfico (uno por día, estable).

**Qué probar en el celular (corte 23):**
1. Abrir un **queso** con precios (están en «Lácteos») → «Ver historial por local».
2. En el gráfico se ve una línea tenue con un puntito arriba por cada acontecimiento que cae dentro del rango
   de fechas de los precios. Hay dos de prueba, ambos de **hoy 28/11** (los precios de la base también son de
   hoy): uno **global** y uno **acotado a lácteos**. Como es uno por día, en un queso se ve uno de los dos (el
   mismo siempre); en un producto no lácteo, el global. Para ver ambos, cambiale la fecha a uno desde el
   panel (Acontecimientos › Editar) y cargá precios de otro día.
3. Tocar la línea: aparece el texto y el día. Tocar un punto de precio sigue mostrando el precio; si hay
   un punto sobre la línea gana el punto.
4. Abrir un producto que **no** es lácteo: se ve el global pero **no** el de lácteos.
5. Desde el panel (Acontecimientos) apagar/borrar uno y ver que desaparece al reabrir la pantalla.
6. En el panel, abrir un producto (Catálogo › Productos): en **Categorías** se agrega y se quita una
   categoría; queda en la auditoría del producto. Un queso ya trae «Lácteos».

**Corte 24 — Zoom y rangos del gráfico (hecho, falta probarlo en el celular).** Diseño en
`docs/superpowers/specs/2026-11-29-zoom-rangos-grafico-design.md`. Pedido del dueño: con 5 años de precios el gráfico se vuelve
inentendible). Por defecto sigue mostrando todo lo que hay. Selector de rango (última semana, mes, año, todo),
zoom, y un **promedio por mes/año** cuando el rango es largo. Lo que se promedia se dice (principio 4:
el límite de lo que se sabe): nada de un promedio que oculte que hay pocos datos. Los acontecimientos fuera
del rango no se dibujan. Solo app (el endpoint de precios puede necesitar agregar por período).

**Decidido en el brainstorming:** los promedios **no** los elige el sistema según el largo del rango: la persona
elige «Ver: Precios / Por mes / Por año», independiente del rango (Semana / Mes / Año / Todo). Sin backend.

**Qué probar en el celular (corte 24):**
0. Cargar datos con `make demo-historial` (2 locales `demo-hist-*` con 5 años de precios del «Alcohol En
   Aerosol»; `make demo-historial-borrar` los saca) y, en el panel (Configuración › Ajustes), **prender**
   `grafico_zoom_activo` y `grafico_promedios_activo` (apagados por defecto: sin eso el gráfico es el de antes).
   Probar también cada uno por separado.
1. «Ver historial por local» de un producto: arriba del gráfico hay dos filas de fichas (Rango y Ver) y una
   leyenda. Por defecto: Todo y Precios, igual que antes.
2. Tocar **Por mes** / **Por año**: la línea pasa a un punto por período y la leyenda dice «Promedio simple
   por mes · N precios». Tocar un punto: período, promedio, cantidad, mínimo y máximo.
3. **Semana / Mes / Año**: se cuentan desde hoy. Si no hay precios en el rango se lee el último precio y su
   fecha. «Todo» vuelve a verlo todo y reinicia el zoom.
4. **Pellizco** para acercar y arrastre con un dedo para desplazarse (con zoom). Sin zoom, un dedo recorre los
   puntos como antes.
5. Los acontecimientos fuera de lo que se ve no aparecen; los de adentro se tocan igual.

**Corte 25 — Clasificación del catálogo (hecho, falta que el dueño lo pruebe en el panel).** Diseño:
`docs/superpowers/specs/2026-11-30-clasificacion-catalogo-design.md`; plan:
`docs/superpowers/plans/2026-11-30-clasificacion-catalogo.md`; detalle técnico en el Doc 2. Solo panel y backend;
la app no cambia (no hay interruptor).
- **Asignar y quitar en masa** (Configuración › Parámetros › Categorías › «Asignar productos»): buscador con filtros,
  selección por página o «los X que coinciden», «Pegar lista de EANs» (hasta 5 000), barra con el conteo exacto.
  Aditivo e idempotente; los descartados entran por defecto.
- **Categoría al alta:** el admin la carga directo, el moderador la sugiere (columna `categoria_ids`); opcional.
- **`sin_categoria`**: motivo **calculado** (no guardado), visible y filtrable en el panel, **sin tocar**
  `estado_calidad` ni la app (hoy casi nadie está clasificado: entrar al puntaje bajaría todo el catálogo).
- La categoría de prueba del 23 (`make categoria-quesos`) se retiró; «Lácteos» quedó como categoría real.
- **Pendiente obligatorio antes de cerrar el release 0.2.x:** `categorias_intercambio_v1` (llevar las categorías
  al formato de intercambio: EAN + nombre; export/import, convergencia, hash, `make` y panel). El
  `catalogo_curado` no las lleva (Doc 9 §7.1).

**Qué probar en el panel (corte 25):**
1. Configuración › Parámetros › Categorías › «Asignar productos» en «Lácteos»: buscar «queso», marcar la página,
   «Seleccionar los X que coinciden», desmarcar alguno y «Asignar». Ver el aviso con las cantidades.
2. Repetirlo: no duplica («ya la tenían»). Probar «Quitar de…» y «Pegar lista de EANs».
3. Catálogo › Productos: columna «Categorías» y el motivo `sin_categoria` en el tablero (clic = filtrar).
4. Alta de un producto nuevo con categorías (Catálogo › Alta); como moderador, sugerir con categorías y
   aprobarlas desde la cola.

**Corte 26 — Parámetros editables** (hecho; Configuración › Parámetros). *Parámetros* = metadata que el sistema
necesita para funcionar en un lugar concreto. Eran archivos de `etl/comun/datos/`; ahora **la base es la fuente de
verdad** y los archivos se borraron (su contenido es la carga inicial de la migración). Diseño:
`docs/superpowers/specs/2026-11-30-parametros-editables-design.md`; detalle técnico en el Doc 2, normalizador en el Doc 7 §9.
- **Envases**: `tipos_envase` (canónico) + `envases_codigos` (códigos y palabras, con `en_nombre` 0/1/2). Los
  formularios de presentación sugieren la lista (no se fuerza: `presentacion` sigue siendo texto).
- **Marcas** (`marcas_alias`) y **marcas prioritarias**: ABM con búsqueda y paginado (~1 650); la marca se sugiere
  mientras se escribe en el alta, la corrección y la ficha.
- **Abreviaturas**: una sola tabla (`token, expansion, contexto, ambigua`) en lugar de tres archivos; las ambiguas son
  una marca, no otra lista.
- El normalizador sigue puro (`fijar_parametros`); el ETL los lee de la base al conectarse. Editar un parámetro **no**
  reescribe el catálogo: el panel avisa «hay cambios sin aplicar» hasta correr **Renormalizar** con `aplicar`.
- **Componente de pestañas** único (`pestanas(grupo)`): Catálogo, Configuración y Parámetros.
- Pendiente (no es de este corte): intercambio de parámetros entre instalaciones (el respaldo propio los incluye).

**Qué probar en el panel (corte 26)** (primero `make migrate`):
1. Configuración › Parámetros: las cuatro pestañas (Categorías, Envases, Marcas, Abreviaturas) y que Catálogo y
   Configuración se ven y navegan igual que antes (con sus globitos de pendientes).
2. Envases: agregar un tipo y un código; cambiar «En el nombre»; borrar. En Catálogo › Alta, el campo
   «Presentación» sugiere los tipos.
3. Marcas: buscar por alias o marca (sin acentos), agregar, editar, borrar; en Catálogo › Alta, escribir una marca
   sugiere las de los parámetros. Marcas prioritarias: agregar y quitar.
4. Abreviaturas: filtrar por tipo, agregar una inequívoca, una con contexto y una ambigua; probar que sin expansión
   exige marcar «ambigua».
5. Tras cualquier cambio aparece «Hay cambios que todavía no se aplicaron al catálogo». En ETL › Renormalizar, correr
   primero el simulacro (cuenta qué cambiaría) y después con «aplicar»: el aviso desaparece.

**Corte 27 — Pulido del panel de admin** (pedido del dueño, menos prioritario que lo que ve el usuario de la
app, pero importante para quien administra). Primero un **componente de pestañas** único (Catálogo, Configuración
y las que vengan), después revisar jerarquía, textos y flujos de cada sección con el dueño.

**Estado del corte 27 (2026-12-04, en curso; diseño en `docs/superpowers/specs/2026-12-01-pulido-panel-design.md`).**
Hecho, probado por el dueño: contenedor centrado (`--ancho-max` 1360 px), navegación lateral agrupada
(Inicio / Revisar / Gente / Sistema), pestañas en tarjeta, títulos con divisor; arreglo de «Productos estrella»
en el dashboard; ayuda compacta (ⓘ) y envases rehechos (selector con ⓘ por opción, ejemplos verificados contra
`etl/comun/normalizar.py`); Marcas y Abreviaturas con textos cortos; Invitaciones; Sugerencias como tarjetas; ficha
de producto ordenada (resumen arriba, conflictos solo si hay, fuentes e historial plegados); Alta por EAN con textos
cortos. **Falta** (otra iteración, con el panel ya en uso): Dashboard, ETL, Moderación, Configuración › Ajustes,
Locales, Usuarios, Precios, Acontecimientos y Auditoría; unificar tono y estilo de tarjetas en esas secciones.

**2.ª tanda (rama `feat/pulido-panel-2`).** Hecho: Dashboard (textos claros, ⓘ de zona horaria y exportación), Usuarios (lista de 7 columnas, ⓘ de karma, ficha con datos técnicos plegados) y

**Ajustes tras la prueba de la 2.ª tanda:** los ⓘ ya no salen en mayúsculas dentro de los encabezados; Acontecimientos resume el alcance («Cat. 1, Cat. 2 y N más»), parte el texto largo en renglones y, con más categorías que `panel_categorias_max_casillas` (20, editable en Ajustes), cambia las casillas por una lista filtrable con selección múltiple; ETL se divide en pestañas (Lanzar, Historial, Programaciones, Almacén) y su historial pierde columnas; Configuración › Ajustes se agrupa en pestañas por tema y «Mensajes de error» queda en la suya; el respaldo con eventos ya no carga cada tabla entera en memoria para calcular su hash (daba `MemoryError`). Anotado para el pulido final: cargar errores nuevos desde el panel; hoy cada regla nace en `services/reglas.py` y la dispara código del backend, así que hay que ver cómo alinearlo con esa forma (no se pueden agregar casos de manera indiscriminada).
Locales (lista de 6 columnas, ⓘ de estados, botones de fusión con el nombre del local). A pedido del dueño,
**«fusionado» es un estado real**: migración `20261208000001_locales_fusionados.sql` (`locales.fusionado_en`).
Fusionar ya no borra el origen: precios, ítems y vínculos del ETL pasan al destino y el origen queda marcado; no se ve
en la app (lista, cerca, por producto), no acepta precios (404), el ETL no lo toma como duplicado ni se exporta, y en el
panel se oculta por defecto (filtro «Sin / Con / Solo fusionados»), su ficha es de solo lectura y no se puede volver a
fusionar. No hay deshacer (los precios ya se mezclaron). Precios (producto y EAN en una columna, ⓘ), Acontecimientos, Auditoría, ETL (textos largos a ⓘ) y
Configuración › Ajustes (cada ajuste con su descripción; mapa `DESC_CONFIG` en `app.js`). «Moderación» no es una pantalla
aparte: vive en la ficha de usuario y ya quedó ordenada. **Falta:** pulido final tras el uso real y unificar estilos.

*Qué probar:* `make admin-web` y recorrer cada sección tocada (Envases: cambiar opción, agregar código; Sugerencias:
aprobar/rechazar/en masa; Invitaciones: crear y anular; ficha: bloquear/desbloquear). En un monitor ancho, que el
panel quede centrado.

**Norte permanente: base confiable y de calidad** (dicho por el dueño). No se logra en un corte, pero todo
lo que ayude a **detectar y hacer visibles** problemas de calidad para corregirlos cuanto antes cuenta, en
cada corte. Después del 25 viene un corte con **utilidades de limpieza** (se define viendo qué dejó el 25).
Anotado también en `docs/10-roadmap.md`.

### Parte A — decisiones tomadas (corte 21, 2026-11-26)

Diseño completo: `docs/superpowers/specs/2026-11-26-cuentas-ligables-design.md`. Resumen:

- Solo **Google** (el flujo email/contraseña queda para otro corte; iOS/Apple, para el 0.6).
- Ligar es **la misma cuenta** (mismo `usuarios.id`/`auth_id`). Entrar con una ya ligada desde otro celular
  funciona sin invitación; un Google nuevo pasa por las defensas del alta.
- La tarjeta «Protegé tu cuenta» sale con karma ≥ 3 (`karma_umbral_ligar_cuenta`) y «Luego» la oculta 7 días;
  desde «Acerca de › Cuenta» se puede ligar siempre.
- Las huérfanas las **reclama un admin** (nunca automático): suma karma, reasigna autoría, la huérfana queda
  `fusionada` (no `baja`, para no marcar el dispositivo).
- Perfil demográfico (nombre, sexo, nacimiento, país): no se pide acá (0.3).
- Android: `applicationId` `dev.crulises.almacenero`; el SHA-1 de la keystore de **release** se registra
  como otro cliente Android en Google Cloud al publicar (`docs/03`).

### Parte A — pendientes menores (anotados, no hechos)

| Qué | Por qué hace falta / qué mejora |
|---|---|
| ✅ **Ligar la cuenta a Google no funciona todavía con el cliente OAuth creado** (reportado por el dueño, 2026-12-04) | A revisar en profundidad en el corte siguiente: probar el flujo completo en un celular real (cliente OAuth Android/Web, SHA-1, `google_ligar` en el backend) y documentar la causa en `docs/03`. | **Diagnosticado (2026-12-05): ver `docs/03`; con cuentas de prueba el rechazo era del backend (alta sin invitación), no de Google; la app ahora pide el código.**
| ✅ Pantalla para el 403 `cuenta_fusionada` en la app | Hoy una cuenta fusionada ve «No pudimos conectar» sin salida. Con una pantalla propia («Esta cuenta se unió a otra: entrá con Google») y el botón «Iniciar sesión con Google», la persona no queda trabada. | **Hecho (2026-12-05): `CuentaFusionadaScreen` con botón «Iniciar sesión con Google»; test en `tarjeta_ligar_test.dart`.**
| ✅ `ya_ligada` (409) como éxito | Si se perdió la respuesta de un ligado anterior, la app dice «No pudimos ligar» aunque la cuenta ya está ligada. Debería refrescar y mostrar «Tu cuenta está ligada»: menos confusión y cero reintentos inútiles. | **Hecho (2026-12-05): la app refresca la sesión y sigue; test en `auth_repository_test.dart`.**
| ✅ El PIN «pegado» al camino de Google | Tras tocar «Iniciar sesión con Google», todo PIN escrito va por Google aunque la persona quiera el alta anónima; si el `id_token` vence (~1 h) cada PIN falla. Un botón «Volver» y reiniciar el token pendiente evita el callejón. | **Hecho (2026-12-05): botón «Volver» (`descartarGooglePendiente`) y el `id_token` pendiente se olvida si falla; tests en `tarjeta_ligar_test.dart` y `auth_repository_test.dart`.**
| ✅ Carreras reclamo ↔ carga / ligado de la huérfana | Una carga en vuelo de la huérfana puede quedar a su nombre tras el reclamo. Es raro (el admin reclama cuentas perdidas); se arregla bloqueando la fila en la carga. Mejora la integridad del karma, no la UI. | **Hecho (2026-12-05): la carga relee el estado al tomar el lock de la fila y responde 403 `cuenta_fusionada`; test en `test_precios.py`.**
| ✅ Rate limit propio en `/google/ligar` | Hoy depende de GoTrue. Con uno propio se corta antes el abuso desde una IP. | **Hecho (2026-12-05: límite por IP con `auth_refresh_por_hora_ip`, test en `test_auth_google.py`).**
| ✅ `proteger_estado` no cubre `fusionada_en` suelto | Dejaría cambiar el destino de una fusión sin pasar por el reclamo. Cerrarlo hace la fusión inalterable a mano; no cambia la UI. | **Hecho (2026-12-05): migración `20261209000001_proteger_fusionada_en.sql` + test.**

### Cortes futuros — ingreso con usuario y contraseña (idea, sin diseñar)

Una vía sin Google para recuperar la cuenta en otro celular. Se diseña en su propio brainstorming; lo ya
hablado: **no** atar la contraseña al `android_id` (cambia con el celular, con el reset de fábrica y con la
keystore con que se firma el APK: justo lo que se quiere cubrir). Va con **usuario + contraseña** propios de
la cuenta (GoTrue lo soporta), sin depender de un servidor SMTP. Costo a decidir: sin email no hay «olvidé mi
contraseña», así que hace falta otra forma de recuperarla (p. ej. un admin la restablece) y evitar que alguien
tome el usuario de otro.

### Parte C — desvío de precios (pedido del dueño, 2026-11-28; se diseña con la validación)

- Si el precio que alguien carga **se desvía mucho de lo cargado últimamente** en ese local (ej. $1200 → $12000,
  un cero de más), la app **avisa** antes de guardar. Si la persona lo quiere cargar igual, puede; entra a la
  cola de validación como **prioritaria**: lo valida o rechaza el grupo y, si nadie lo toma, **un admin**.
- Varias cargas el mismo día, en el mismo local y con precios muy distintos: **por ahora se muestran todas**.
  Más adelante: validación más dura y castigo de karma a quien desvía sin motivo (una variación de 100%, e
  incluso saltos de 15%, entre carga y carga en el mismo local es raro). Primero la validación grupal (puede
  haber un **acontecimiento** que lo explique: el corte 23 ayuda) y, si no hay explicación, el admin. **No se
  aceptan todos los precios como si nada.**
- Abiertas: umbral de desvío (¿por categoría? ¿relativo al historial del local?), qué se compara (última carga,
  mediana de las últimas N) y cómo evitar que el aviso se use para ensayar el límite.

## Corte 28 — Parte B: precios por refrescar (misiones) (2026-12-08, falta probarlo en el celular)

Diseño: `docs/superpowers/specs/2026-12-08-precios-por-refrescar-design.md`; plan:
`docs/superpowers/plans/2026-12-08-precios-por-refrescar.md`. Detalle técnico en el Doc 2, «Misiones».

**Qué es.** A quien está en un supermercado o despensa **habilitado** la app le pide cargar o refrescar lo
que más falta: un producto muy consultado que ese local no tiene (`sin_precio`) o un precio ya viejo
(`refrescar`). Se llama **misión**. Es opcional, chica (1 a 3 toques) y paga karma. Se puede ignorar, y
«Ahora no» / «No lo encuentro» quedan registradas (no suman karma): es la métrica para saber a quién
pedirle más adelante.

**Decisiones tomadas con el dueño (2026-12-08):**
- **Entrega dentro de la app** (barra inferior Inicio / Misiones con globito + aviso en el inicio). El push
  por ubicación con la app cerrada queda para el 0.4; el endpoint ya sirve para eso.
- **Las misiones se calculan, no se guardan:** nada vence ni se acumula. Solo se guarda la **reserva** por
  persona (4 h) y sus **respuestas**. Si otra persona refresca, la misión se cae sola. Sin competencia.
- **Demanda** = personas **distintas** que escanearon el producto (con `encontrado=true`) en los últimos
  30 días; no cuentan cuentas nuevas ni con poco karma. Mínimo 3 personas (configurable).
- **Puntaje** = personas × peso de necesidad (sin precio 3, rojo 2, amarillo 1) × prioridad del rubro.
- **Solo en locales habilitados** (`locales.misiones_habilitadas`, desde la ficha del local en el panel).
- **«Sigue igual»:** un toque guarda un precio nuevo con el mismo valor (renueva la frescura). Está en la
  misión y en la fila del precio amarillo/rojo de la ficha (si el local está a ≤ 500 m). Karma chico
  (1). «No lo encuentro» no paga y necesita 2 personas distintas para esconder la misión del local.
- **Todo lo tunable está en Configuración › Ajustes › Misiones** y los rubros prioritarios en Parámetros ›
  Categorías (columna «Prioridad en misiones»). El tablero (mostradas / cumplidas / rechazadas / «no lo
  encuentro») está en el Inicio del panel.

**Qué probar en el celular:**
1. En el panel: ficha de un súper → «Activar misiones». Tienen que existir productos escaneados por 3
   personas distintas y con precio en otro local (o bajar `mision_min_personas` para probar).
2. Pararse en ese local con el GPS prendido: el globito de «Misiones» y el aviso arriba del inicio.
3. En Misiones: **Cargar** (abre el precio con el local fijo), **Sigue igual** (solo en precios viejos),
   **No lo encuentro** y **Ahora no** (la tarjeta se va; no suman karma).
4. Con otro celular en el mismo local: tienen que recibir misiones distintas.
5. En la ficha de un producto con precio amarillo/rojo en un local cercano: «¿Sigue igual?».

**Pendientes / riesgos asumidos (anotados, no hechos):**
- Un «sigue igual» falso crea un precio fresco falso hasta que exista la **validación (parte C)**. Por
  ahora: karma chico, tope diario y topes de carga. En C: que el karma completo llegue cuando otra persona
  lo confirma, y que un precio dudoso genere una misión de validar para otra persona (el esquema ya admite
  el tipo `validar`).
- La demanda sale de `eventos`; si se exportan/vacían (corte 19c) la ventana se acorta.
- El panel web no tiene suite de tests: las pantallas nuevas (locales, categorías, ajustes, inicio) se
  revisaron leyendo el código, hay que mirarlas tras `make admin-web`.
- Sin push, sin aviso con la app cerrada, sin gamificación (0.3/0.4). iOS fuera de alcance.

## Corte 29 — Parte C, primer corte: confirmaciones de precios (2026-12-14, falta probarlo en el celular)

Diseño: `docs/superpowers/specs/2026-12-13-validacion-colaborativa-design.md`; plan:
`docs/superpowers/plans/2026-12-14-validacion-confirmaciones.md`. Objetivo elegido por el dueño: **dar
confianza al ver** (antes que frenar precios falsos). «No» pide el precio que se ve.

**Con un solo celular:** `make demo-colaborativo` (centrado en tu último local cargado a mano, o `LAT=... LNG=...`)
deja un súper habilitado a ~45 m con misiones (`sin_precio` y `refrescar`), precios ajenos para «¿Está bien?
Sí / No» (uno ya confirmado por otra persona) y uno viejo para «Sí» que renueva. Pararse a menos de 150 m de él;
`make demo-colaborativo-borrar` lo saca todo.

**Qué probar en el celular** (con la demo no hace falta una segunda cuenta; sin ella, hacen falta dos y estar en el local):
1. Con la cuenta A, cargar un precio. Con la B, en la ficha: «¿Está bien?» → **Sí**. Tiene que aparecer
   «Confirmado por 1 persona».
2. **No**: escribir otro precio. Pasa a ser el vigente y la cuenta vuelve a cero.
3. Sobre un precio propio no aparecen los botones.

**Queda para el segundo corte de C:** aviso por desvío al cargar, cola de validación, misiones `validar`,
penalización por karma y retener el karma hasta la confirmación. Tener en cuenta: las cuentas del **mismo
celular** no suman, así que no sirve probarlo alternando cuentas en un solo teléfono.

## Corte 30 — Parte C: aviso por desvío (2026-12-24, falta probarlo en el celular)

Al cargar un precio que se aleja mucho de lo cargado en ese local, el servidor responde 422
`precio_desviado` sin guardar y la app pregunta «¿Está bien $X?» mostrando el último: **Corregir** o
**Sí, guardar** (reenvía con `confirmar_desvio`). Vale para la carga común, la de una misión y el «No» de la
ficha; no para «Sí» ni «Sigue igual», que repiten el valor vigente.

Criterio, editable en el panel (Ajustes › Aviso por desvío):

- `desvio_modo` = `porcentaje` (por defecto): distancia al **último** precio del local mayor que
  `desvio_porcentaje` (50).
- `desvio_modo` = `desviaciones`: distancia al **promedio** de los últimos 10 mayor que
  `desvio_desviaciones` (3) desviaciones estándar. Con menos de 3 precios o todos iguales, rige el porcentaje.
  Ojo: un historial muy estable hace que un remarque chico ya pregunte.
- Umbral 0 = sin aviso. Sin precio previo no se pregunta.

Sin hacer (de «Parte C — desvío de precios»): marcar la carga forzada y priorizarla en una cola, castigo de
karma, umbral por categoría, frenar el ensayo del límite.

## Reglas que ya están decididas (de `docs/10-roadmap.md`)

1. La app es **guía, no tracker financiero**: sin «lo compré», sin ahorro acumulado.
2. **El orden de los precios no se vende**: una recomendación se calcula solo con precios.
3. **Nunca mostrar vacío**: sin precio → «Sé el primero en cargarlo» (ya hecho en el corte 20).
4. Mostrar el límite de lo que se sabe: frescura y distancia siempre visibles.
5. Karma: refrescar y cubrir lo que falta valen más; **nada de premiar spam** (anti-spam del corte 9).

## Decisiones abiertas (a cerrar en el brainstorming de cada parte)

- **A.** ¿Qué pasa con la cuenta anónima al ligarse (se conserva el mismo `usuario`)? ¿Se permite abrir
  sesión con una cuenta ya ligada desde un celular donde ya hay otra? Qué hacer con las «huérfanas»
  existentes. Cómo se mezcla con `ANDROID_ID` y las bajas (Doc 4 §9 del plan 0.1).
- **B.** *(Cerrada en el corte 28.)* El umbral sale de los umbrales de frescura de siempre; «lo más consultado» =
  personas distintas que escanearon; contra la basura: solo locales habilitados, geofence, topes y karma
  chico para «sigue igual».
- **C.** Cuántas confirmaciones hacen falta, qué hace una discrepancia, qué karma da validar y qué
  pasa si valida alguien con karma bajo o del mismo dispositivo.
- **D.** Los mínimos exactos (cantidad de precios, antigüedad, distancia) y cómo se muestra «no hay
  datos suficientes».

## Fuera de este release
Perfil, lista de compras y gamificación (0.3); notificaciones (0.4); offline (0.5); apertura, deploy,
tiles propios y patrocinio (0.6).
