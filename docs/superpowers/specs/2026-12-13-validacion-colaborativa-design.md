# Parte C (primer corte) — Confirmaciones: cuánto creerle a un precio (0.2.x)

Estado: **aprobado** (2026-12-14). Plan del release: `docs/04-plan-v0.2.md`, parte C.
Ante una duda de comportamiento gana el Doc 1; ante una duda técnica, el Doc 2.

## Intención

Que quien mira un precio sepa cuánto creerle. Hoy solo ve la fecha; con esto ve además si otras personas,
paradas en el local, dijeron que está bien. Es también la primera respuesta al «sigue igual» falso de B:
un precio sin respaldo no se distingue de uno confirmado, y ahora sí.

## Qué entra y qué no

Entra: «¿Está bien?» **Sí / No** en la ficha, «Confirmado por N personas», karma por confirmar.

No entra (segundo corte de C): aviso por desvío al cargar, cola de validación, misiones `validar`,
penalización de karma por un «No», retener el karma hasta la confirmación.

## Lo que ve la persona

En cada fila de precio por local de la ficha:

```
Día Sur        $1.250   hace 2 días
✓ Confirmado por 2 personas
¿Está bien?    [Sí]  [No]
```

- La línea «Confirmado por…» aparece solo si N ≥ 1. **Sin confirmaciones no se muestra nada** (con pocos
  usuarios serían casi todos, y marcarlos restaría confianza).
- «¿Está bien?» aparece solo si el local está cerca (mismo criterio que hoy «¿Sigue igual?»; el servidor
  exige el geofence), el precio vigente no es de la persona y todavía no votó.
- **Sí:** un toque. Si el precio está viejo, además lo renueva (es el «sigue igual» de B, ahora con voto).
  Si está fresco, solo suma la confirmación.
- **No:** abre la carga de precio de siempre, con ese local elegido. La persona escribe lo que ve y pasa a
  ser el vigente; el anterior queda en el historial. Si escribe el mismo valor, cuenta como «Sí».
- Sobre un precio **propio** y viejo sigue estando «¿Sigue igual?», como hoy, sin voto.

## Qué es «N personas»

El **valor vigente** es la racha de cargas seguidas más recientes con el mismo precio, para ese producto en
ese local. Respaldan ese valor las personas que lo cargaron durante la racha y las que votaron «ok» sobre
cualquiera de sus cargas. N = personas **distintas**, sin contar a quien abrió la racha.

- Si alguien carga otro precio, la racha se corta y la cuenta vuelve a cero.
- Quien cargó en cualquier punto de la racha ya respalda: no ve «¿Está bien?».
- No cuentan las cuentas dadas de baja o fusionadas.
- No cuentan las cuentas restringidas por karma ni las del **mismo dispositivo** que quien abrió la racha
  (frena confirmarse a uno mismo con otra cuenta).
- Se calcula al pedir la ficha; no se guarda ningún contador.

## Datos y backend

- Sin tabla nueva: `validaciones` (`precio_id`, `user_id`, `resultado ok|mal`, única por precio y persona)
  existe desde el esquema inicial y nadie la escribe. El reclamo de cuentas y el borrado de precios del
  panel ya la contemplan.
- `POST /v1/precios/{id}/confirmar` (ubicación y precisión): exige el permiso de cargar, geofence, que `id`
  sea el precio vigente (409 `precio_cambio`: la app recarga la ficha) y que no sea propio. Repetirlo no
  suma nada. Si el precio está viejo, inserta la carga nueva como `sigue_igual`.
- `POST /v1/precios` acepta `corrige_precio_id` (el «No»): guarda la carga y anota `mal` sobre el precio
  anterior, o `ok` si el valor es el mismo. No se combina con `sigue_igual`.
- Un «sigue igual» sobre un precio ajeno (ficha o misión) también anota `ok`.
- `GET /v1/productos/{ean}/precios/vigentes` suma por fila `precio_id`, `confirmaciones`, `es_mio` y
  `ya_voto`.
- Una sola migración: los votos se borran en cascada con su precio.

## Karma

| Qué | Puntos | Parámetro |
|---|---|---|
| Confirmar un precio fresco | 1 | `karma_validar` |
| Confirmar uno viejo (lo renueva) | el de «sigue igual», no los dos | `karma_sigue_igual` |
| A quien abrió la racha, con la **primera** confirmación | 1 | `karma_confirmado` |
| Tope diario por confirmar | 10 | `validacion_karma_max_dia` |
| «No» | lo de una carga normal | — |

El bono de quien abrió la racha sale del tope diario de **quien vota**: sin eso, dos cuentas alternando
valores sumaban sin límite.

Nadie pierde karma por un «No»: con pocos datos no se sabe quién se equivocó o si hubo un remarque
(Doc 1, «Conflicto de precios»). Los parámetros van a `config` y aparecen solos en el panel.

## Pruebas

Backend (pytest contra Postgres real): la cuenta (racha, corte al cambiar el precio, mismo dispositivo,
cuenta restringida), confirmar (geofence, propio, repetido, precio que ya cambió, viejo que renueva),
corregir (`mal` / mismo valor) y karma con su tope. App (flutter test): cuándo aparecen la línea y los
botones, «Sí», «No» y el aviso de precio cambiado.

## Enfoques considerados

1. **Guardar las confirmaciones en `validaciones` (elegido):** queda quién confirmó y quién desmintió,
   que sirve después para el antifraude.
2. Cada «Sí» es un precio nuevo igual: menos código, pero llena el historial de filas repetidas y no deja
   registro de los «No».

Sobre el «No»: se eligió pedir el precio (frente a solo marcar en duda, o ambas) para probar; así quien mira
siempre ve un número.

## A criterio de quien construye

Textos de la UI, disposición de la fila, nombres internos y valores por defecto.

## Decisiones que tomé yo (revisalas)

- Sin confirmaciones no se muestra nada.
- Las cargas repetidas del mismo valor por otras personas cuentan como confirmación.
- No cuentan las del mismo dispositivo ni las cuentas restringidas.
- Karma y tope de la tabla.
