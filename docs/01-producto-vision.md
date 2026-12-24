# Doc 1 — Producto y visión

App de precios compartidos. Documento de producto: qué es, para quién y cómo se
debe comportar. Fuente de verdad para decisiones de comportamiento.

## Problema

Comparar precios de un producto entre locales obliga a recorrerlos uno por uno.
Es lento y se hace en soledad.

## Solución

Un registro colaborativo de precios. Cada usuario carga el precio de un producto
en el local donde está parado. El resto ve esos precios sin tener que ir. Entre
todos mapean el precio de un mismo artículo en varios locales a la vez.

## Usuarios y acceso

- Arranca como grupo cerrado (amigos, ~50 personas).
- Se diseña como si fuera abierto: cualquiera podría crearse usuario.
- Un switch de configuración (admin) define el modo de acceso: abierto / solo
  invitación / alta manual por admin.

## Identidad

- El usuario arranca anónimo, para no poner fricción.
- Luego puede ligar su cuenta a email o social (Google primero; otros más adelante).
- Al ligarse, el usuario anónimo se atribuye a la persona real.
- Cada carga y cada validación quedan atribuidas a un usuario.
- **Asociar una cuenta de Google (corte 21).** Es la **misma cuenta**: conserva karma, alias e historial; solo
  gana una identidad con la que recuperarla. La app lo ofrece con una tarjeta «Protegé tu cuenta» cuando
  el karma llega a 3 (configurable), con «Luego» (se oculta 7 días), y siempre desde «Acerca de › Cuenta».
  Quien reinstala o cambia de celular usa «Iniciar sesión con Google» en la pantalla de invitación. Un Google
  nuevo pasa por las mismas puertas que un alta anónima (modo de acceso, invitación, baja del dispositivo).
- **Cuentas huérfanas.** Si alguien perdió su cuenta anónima, un **admin** la reclama para su cuenta
  ligada desde el panel (con motivo, queda en la auditoría): se suman los karmas, las cargas pasan a la
  cuenta destino y la huérfana queda `fusionada`. Nunca es automático ni lo pide el usuario.
- Del Google solo se guarda el email, y no se muestra a nadie (el panel solo dice «tiene email»). Perfil
  demográfico y entrar con email y contraseña quedan para otros cortes.

## Modelo conceptual

Dos clases de producto, tratadas distinto:

- **Canónico**: tiene código de barras (EAN). Identidad global; mismo EAN = mismo
  producto en todo el país. Se siembra desde Open Food Facts.
- **Genérico / local**: pan casero, miel, productos de balanza. Sin identidad
  global. Se compara por categoría, nunca por identidad. Está atado al local (el
  pan de un local no es el de otro). Se etiqueta como "parecido", no "igual".

Nota de balanza: un EAN que empieza con `2` es interno del local (peso/precio
variable), no global. Se trata como genérico.

Entidades:

- Producto (canónico o genérico).
- Local (negocio físico o emprendimiento).
- Precio: apunta a un producto + un local + una fecha.
- Usuario: con karma / reputación.

El tamaño y la unidad (500 g, 1 L) se guardan siempre, para calcular precio por
kilo/litro y comparar productos de distinto tamaño.

## Reglas de comportamiento

### Frescura del precio

- En Argentina la inflación envejece precios rápido. Ventana inicial: ~1 mes,
  configurable por rubro.
- Siempre se muestra la fecha del precio, bien visible.
- La confianza decae con el tiempo: verde → amarillo → rojo (umbrales configurables).
- Un precio viejo puede mostrarse con una estimación visual ajustada por IPC/REM
  del INDEC, SIEMPRE marcada como estimación y NUNCA guardada como precio real.
  En el interior el índice nacional es poco confiable; mejor pedir precio fresco
  que estimar.

### Confirmaciones de precios (corte 29)

- En la ficha, cada precio por local puede mostrar **«Confirmado por N personas»**. Sin confirmaciones no se
  dice nada: con pocos usuarios serían casi todos y marcarlos restaría confianza.
- Estando en el local, sobre un precio ajeno: **«¿Está bien?» Sí / No**. «Sí» confirma (y si ya envejeció, lo
  renueva). «No» pide el precio que la persona ve, que pasa a ser el vigente; el anterior queda en el
  historial. Nadie pierde karma por un «No».
- Cuenta como respaldo que otra persona cargue el mismo valor. No cuentan quien lo cargó, las cuentas
  restringidas ni las del mismo celular que quien lo cargó. Si el valor cambia, la cuenta vuelve a cero.

### Aviso por desvío (corte 30)

- Si el precio que se está cargando se aleja mucho de lo cargado en ese local (un cero de más), la app
  pregunta **«¿Está bien?»** mostrando el último, antes de guardar. No prohíbe: quien lo vio en la góndola
  puede guardarlo igual. Desde qué diferencia pregunta lo define el admin (porcentaje o desviaciones estándar).

### Misiones por refrescar (corte 28)

- A quien está en un **supermercado o despensa habilitado** la app puede pedirle cargar o refrescar lo que
  más falta en ese local: un producto muy consultado que no tiene precio ahí, o un precio ya viejo. Se llama
  **misión**. Es **opcional**: la app sigue siendo, ante todo, para consultar precios, y ignorar una misión
  no tiene costo ni culpa.
- Qué se pide sale de la **demanda real** (personas distintas que escanearon el producto, no escaneos
  sueltos) y de la **necesidad** (sin precio pesa más que un precio rojo, y este más que uno amarillo). Un
  admin puede marcar rubros prioritarios. A dos personas en el mismo local no se les piden las mismas.
- Cumplir una misión suma un poco más de karma que cargar de pasada. **«Sigue igual»** (repetir el último
  precio con un toque) renueva la frescura y suma poco: es una confirmación, no una carga nueva.
  **«No lo encuentro»** y **«Ahora no»** no suman karma (la salida honesta no se premia) y quedan
  registradas; con «No lo encuentro» de dos personas distintas la misión se esconde un tiempo, porque en un
  local grande no encontrarlo no prueba que no esté.
- Nada se acumula ni se compara entre personas: no hay rachas ni ranking (eso es gamificación, 0.3).

### Historial de un producto en un local (transparencia)

- Desde la ficha se puede ver **cómo se movió el precio de ese producto en un local**: para saber si un
  descuento es real. Es una pantalla de **un producto en un local**, con el nombre del local (y su
  distancia) y el del producto.
- El local por defecto es **el más cercano**; se puede cambiar por otro de los cercanos. Solo aparecen
  locales **verificados** (su ubicación es confiable) y dentro del radio de precios; un local que no
  tiene precios de ese producto se dice claro, nunca queda un vacío.
- Cada precio muestra su fecha y **cuánto subió o bajó contra el anterior en ese local**. El gráfico usa
  escala lineal: no exagera ni esconde un cambio.
- **Rangos, zoom y promedios (corte 24).** El gráfico muestra por defecto todo lo que hay, con cada precio
  cargado. La persona puede acotar el rango (semana, mes, año, todo, contados desde hoy), acercar con
  pellizco y desplazarse, y **elegir** ver un promedio por mes o por año en vez de los precios sueltos. La app
  nunca cambia sola de uno a otro. Siempre dice qué se está viendo («Precios sueltos · 3 entre 31/10 y
  29/11», «Promedio simple por mes · 212 precios»); el promedio es simple (no pondera por cuánto duró cada
  precio) y un período sin precios no tiene punto. Un rango sin precios no queda vacío: dice el último
  precio conocido y su fecha. Los acontecimientos fuera de lo que se ve no se dibujan. Cada parte (rango y
  zoom; promedios) tiene un **interruptor en el panel**, apagado por defecto: se muestra cuando se decide.
- Es una guía, no un tracker financiero: no acumula nada ni sigue gastos.
- **Acontecimientos (corte 23).** Sobre el gráfico se dibujan, como líneas verticales, hechos con fecha que
  un admin cargó («Aumento de combustibles 30%»), para que se vea qué pudo mover un precio. Al tocar la
  línea se ve el texto y el día. Es **contexto, no causa**: la app no afirma que el hecho explique el salto.
  Son **globales** o **acotados a categorías**; uno acotado solo se ve en productos de esas categorías y
  **nunca en uno sin clasificar** (mostrarlo sugeriría una causa que no se sabe si aplica). Si hay dos el
  mismo día se muestra uno. Cargarlos es cosa de un admin, desde el panel.
- **Categorías (= rubros).** Un solo concepto, plano y **atómico** (una idea por categoría: «Lácteos» y
  «Refrigerados» son dos, nunca «Lácteos y refrigerados»), como «Combustibles»; un producto puede tener
  varias. Las edita un admin (Configuración › Parámetros).
  **Clasificar el catálogo (corte 25):** un admin asigna (o quita) una categoría a muchos productos a la vez
  desde el panel —pegando EANs o con «todos los resultados» de una búsqueda— y la categoría se puede cargar
  al dar de alta un producto (el admin directo, el moderador como sugerencia), siempre **opcional**. Un
  producto sin categoría **no se esconde ni baja de calidad**: solo queda marcado «sin categoría» para quien
  administra, que lo ve y lo filtra en el panel. A la persona que usa la app no le cambia nada.

### Conflicto de precios

- Ante dos precios distintos para el mismo producto y local en la misma ventana,
  gana el más nuevo.
- Puede no ser un error: un remarque (llegó mercadería nueva) hace que ambos
  hayan sido válidos en su momento. No se penaliza karma por esto.
- El conflicto manda el producto a una cola de validación prioritaria.

### Karma / reputación

- Se gana cargando bien y validando bien. También cuando otro valida como correcta
  una carga propia.
- Se pierde al acumular calificaciones negativas.
- Una validación solo cuenta en contra si cae dentro de la ventana de frescura.
  Fuera de eso es un precio nuevo, no una corrección.
- Las cargas de usuarios con karma bajo entran a validación con más lupa. Si
  resultan correctas, el premio de karma es mayor.

### Anti-spam

- No se puede identificar el hardware de forma confiable (limitación de iOS/Android).
  No intentarlo.
- Orden de defensa: (1) reputación de la cuenta, (2) attestation del dispositivo
  (Play Integrity / App Attest) para frenar emuladores y apps truchadas, (3) rate
  limiting y señales de comportamiento raro.
- La reputación vive en la cuenta, no en el dispositivo: un celular vendido no
  castiga al nuevo dueño.

### Medios de pago y recargo

- El precio que se carga es siempre el de góndola / lista (uno solo).
- Los medios de pago y recargos viven en el perfil del local, no en cada precio.
- Muchos locales de barrio cobran recargo por tarjeta (hasta 15-20%). Se captura
  a nivel local.
- Mini-encuesta opcional al salir del local ("¿te cobraron recargo?"): enriquece
  el catálogo de locales.
- Campos por medio de pago a nivel producto: futuro, no ahora.

### Ubicación

- Leer precios: desde cualquier lado, sin pedir ubicación.
- Cargar o validar precios: requiere estar cerca del local (geofence, ej. 150 m).
  Así se evita el ruido de gente cargando desde la casa.

## Principios de UX

- La app decide, el usuario confirma. Cada pregunta es fricción; sacar preguntas.
- Carga en 2-3 toques: detecta el local por ubicación, escanea, un solo campo
  (precio), confirma.
- Modo relevamiento: escanear-precio-escanear-precio en loop, para cargar varios
  productos en una vuelta al local.
- Recordar último local y productos. Alta de producto nuevo mínima.
- La falta de fricción empuja la carga correcta. Sumada a gamificación (futuro),
  arma un bucle de retroalimentación sano.

## Creación de locales

- Por ahora solo el admin crea locales (desde la app con superusuario estando en
  el local, o desde un navegador con mapa).
- Permite inventariar locales y sumar emprendimientos de comida.
- Abrir la creación a cualquiera es una puerta de spam: se evalúa a futuro si el
  proyecto crece.

## Fuera de alcance (futuro)

Cuándo llega cada cosa: `docs/10-roadmap.md` (un plan por release, `docs/04-plan-v0.2.md` en adelante).
OAuth con Apple ID (Google ya está, corte 21) y los productos pesables/genéricos también están en esa lista.

- Validación colaborativa completa y gamificación con recompensas.
- Modo offline y sync.
- Opiniones / calidad de producto (subjetivo).
- Apertura del alta de locales y del registro de usuarios.
- Panel web de admin (ver y corregir todo, validar locales del ETL, listar usuarios
  anónimos y registrados): requisitos en `docs/04-plan-v0.1.md` (§8).
- iOS.
- Orden por reputación del local y lista de **locales patrocinados** (un local
  paga para que su producto aparezca primero, siempre marcado «Patrocinado» y
  separado del ranking; nunca altera el mapa ni el «Más barato»). Propuesta
  técnica y UI de admin en `docs/04-plan-v0.1.md` (§5).
