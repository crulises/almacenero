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
| B | **Precios por refrescar** | Lista, para el local donde estás, de los productos con precio viejo (más de N días) o sin precio, **priorizada por lo que más se consulta** (`eventos`, corte 19b). Refrescar vale más karma que cargar algo fresco. | 19b |
| C | **Validación colaborativa y cola** | Una persona confirma o desmiente el precio que cargó otra; la cola de validación; la tarjeta «precios validados» del dashboard (hoy en 0). Afecta al karma. | A |
| D | **Línea de ahorro en la ficha** | «Ahorrás 12% yendo a X». Solo con mínimos de datos, frescura y descontando la distancia. **No acumula nada.** | C (confianza del dato) |

| 22 | **Historial de precios por local** | Pantalla desde la ficha: el precio de un producto en un local (el más cercano, cambiable) con gráfico lineal, mapa «Vos»/«Local» y variación contra el precio anterior. Transparencia: ver si un descuento es real. | — |
| 23 | **Acontecimientos en el gráfico** | Marcas manuales («Aumento de combustibles 30%») cargadas desde el panel de admin y dibujadas como líneas verticales. Globales por defecto, acotables por categoría; uno por día. Incluye las **categorías** (ABM + asignar productos en masa). | 22 |
| 24 | **Clasificación del catálogo** | Categoría al dar de alta/sugerir un producto (opcional), motivo «sin categoría» en la calidad y filtros del panel. | 23 |
| 25 | **Envases normalizados** | Tabla de tipos de envase (con sinónimos) para que la presentación no sea texto libre. | — |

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

## Cortes 23, 24 y 25: acontecimientos, clasificación y envases (planificados, 2026-11-28)

Diseño del 23: `docs/superpowers/specs/2026-11-28-acontecimientos-design.md`. Vocabulario decidido con el
dueño: **acontecimiento** (no «hito») y **categoría = rubro** (un solo concepto, plano).

**Corte 23 — Acontecimientos.** Tablas `categorias`, `productos_categorias` (muchos a muchos),
`acontecimientos` y `acontecimientos_categorias`. Un acontecimiento sin categorías es global; acotado, solo
le toca a productos que comparten una categoría, así que **hoy los acotados no se ven en ningún producto**
(nadie está clasificado). ABM de ambos en el panel, asignación de productos a una categoría **en masa**,
endpoint `GET /v1/productos/{ean}/acontecimientos` y líneas verticales en el gráfico (uno por día, estable).

**Corte 24 — Clasificación del catálogo** (el dueño: «lo más probable es este release»).
- La categoría se puede cargar al **dar de alta** un producto (moderador por sugerencia, admin directo) pero es
  **opcional**.
- Sin categoría, el producto queda etiquetado **incompleto**. Cuidado: hoy nadie tiene categoría, así que si
  entrara al puntaje de `estado_calidad` (Doc 7 §6) bajaría de golpe todo el catálogo. Propuesta: un
  **motivo `sin_categoria`** visible y filtrable en el panel, **sin cambiar** `estado_calidad` ni lo que la
  app muestra; decidirlo en el brainstorming del corte.
- Entra la categoría en las sugerencias de moderadores y, si hace falta, en el intercambio (`docs/09`).

**Corte 25 — Envases normalizados.** Hoy `presentacion` es texto libre: cada persona escribe «spray»,
«aerosol» o «atomizador», con otra ortografía. Idea: una tabla de **tipos de envase** (nombre canónico +
sinónimos), con una carga inicial de los más vistos en los datos (arranca de `etl/comun/datos/envases.csv`
y de los valores reales de `presentacion`), editable desde el panel; el alta/sugerencia elige de la lista y
el ETL y el normalizador mapean los sinónimos. Se diseña en su propio brainstorming (migración de los
valores actuales, qué pasa con los que no mapean, impacto en `docs/08` y `docs/09`).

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
| Pantalla para el 403 `cuenta_fusionada` en la app | Hoy una cuenta fusionada ve «No pudimos conectar» sin salida. Con una pantalla propia («Esta cuenta se unió a otra: entrá con Google») y el botón «Iniciar sesión con Google», la persona no queda trabada. |
| `ya_ligada` (409) como éxito | Si se perdió la respuesta de un ligado anterior, la app dice «No pudimos ligar» aunque la cuenta ya está ligada. Debería refrescar y mostrar «Tu cuenta está ligada»: menos confusión y cero reintentos inútiles. |
| El PIN «pegado» al camino de Google | Tras tocar «Iniciar sesión con Google», todo PIN escrito va por Google aunque la persona quiera el alta anónima; si el `id_token` vence (~1 h) cada PIN falla. Un botón «Volver» y reiniciar el token pendiente evita el callejón. |
| Carreras reclamo ↔ carga / ligado de la huérfana | Una carga en vuelo de la huérfana puede quedar a su nombre tras el reclamo. Es raro (el admin reclama cuentas perdidas); se arregla bloqueando la fila en la carga. Mejora la integridad del karma, no la UI. |
| Rate limit propio en `/google/ligar` | Hoy depende de GoTrue. Con uno propio se corta antes el abuso desde una IP. |
| `proteger_estado` no cubre `fusionada_en` suelto | Dejaría cambiar el destino de una fusión sin pasar por el reclamo. Cerrarlo hace la fusión inalterable a mano; no cambia la UI. |

### Cortes futuros — ingreso con usuario y contraseña (idea, sin diseñar)

Una vía sin Google para recuperar la cuenta en otro celular. Se diseña en su propio brainstorming; lo ya
hablado: **no** atar la contraseña al `android_id` (cambia con el celular, con el reset de fábrica y con la
keystore con que se firma el APK: justo lo que se quiere cubrir). Va con **usuario + contraseña** propios de
la cuenta (GoTrue lo soporta), sin depender de un servidor SMTP. Costo a decidir: sin email no hay «olvidé mi
contraseña», así que hace falta otra forma de recuperarla (p. ej. un admin la restablece) y evitar que alguien
tome el usuario de otro.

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
- **B.** El umbral N (¿por categoría?), cómo se mide «lo más consultado» y cómo se evita que la cola se
  vuelva un incentivo a cargar basura.
- **C.** Cuántas confirmaciones hacen falta, qué hace una discrepancia, qué karma da validar y qué
  pasa si valida alguien con karma bajo o del mismo dispositivo.
- **D.** Los mínimos exactos (cantidad de precios, antigüedad, distancia) y cómo se muestra «no hay
  datos suficientes».

## Fuera de este release
Perfil, lista de compras y gamificación (0.3); notificaciones (0.4); offline (0.5); apertura, deploy,
tiles propios y patrocinio (0.6).
