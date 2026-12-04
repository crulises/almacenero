# Corte 27 — Pulido del panel de admin (diseño)

Fecha: 2026-12-01. Alcance: `admin-web/` (index.html, app.js, style.css). Sin cambios de API ni de la app Flutter.

## Por qué
El panel está armado desde cómo funciona el sistema por dentro, no desde lo que quiere hacer quien administra.
Uso real del dueño (en orden): **crear invitaciones, revisar fichas, revisar sugerencias/altas**. Dashboard, ETL y
similares son información resumida para saber cómo anda el sistema y si hay que escalar.

## Metas / no metas
- Metas: contenedor centrado con ancho máximo; ayuda contextual reutilizable (ⓘ); textos y flujos pensados desde la
  tarea; tono unificado (español rioplatense, voseo).
- No metas: cambios de API, nuevas funciones, rediseño visual completo, tocar la app.
- Antimeta: que el pulido rompa flujos que ya andan (se prueba cada sección en el navegador).

## Enfoque (elegido: sección por sección, release controlado)
Alternativas descartadas: (a) reescribir todo el panel de una (riesgo alto, el dueño no puede probar por partes);
(b) solo CSS global (no resuelve textos confusos). Se hace **una sección por vez**; al terminar cada una se le dice
al dueño qué probar y recién entonces sigue la próxima. Orden:

1. **Layout**: `.app` pasa a un contenedor centrado con `max-width` (~1280px; sin cubrir un monitor ultra wide),
   menú lateral dentro del contenedor, tablas que desbordan hacen scroll interno. Afecta a todas las secciones.
2. **Componente ⓘ** reutilizable (`ayuda(clave)` en Alpine + estilos): botón accesible (teclado/foco) que abre un
   popover corto con texto y, si corresponde, **ejemplos según la opción elegida**. Textos de ayuda en un único
   objeto `AYUDAS` en app.js.
3. **Parámetros › Envases**: reemplazar el `select` de 0/1/2 por opciones con nombre claro + ⓘ que responde
   «¿qué pasa con el nombre si elijo cada una?». Semántica real (`etl/comun/normalizar.py`, paso 9, y Doc 7):
   - **Solo código de la fuente** (0): se reconoce únicamente como sufijo/código de la fuente (`BOT-750-ml.`, `lat`);
     la palabra suelta en el nombre no se toca. Ej.: «Aceite Girasol Pet» queda así.
   - **También palabra suelta si hay tamaño** (1): si el nombre trae un tamaño y todavía no hay presentación, la
     palabra pasa a presentación y sale del nombre. Ej.: «Desodorante Spray 250 ml» → nombre «Desodorante»,
     presentación aerosol, 250 ml. Sin tamaño, no.
   - **Además, si es la última palabra** (2): igual que 1 y también cuando es la última palabra aunque no haya
     tamaño. Ej.: «Aceite Oliva Ext Virg PET» → presentación pet, nombre «Aceite Oliva Ext Virg».
   Los ejemplos se verifican contra el normalizador antes de escribirlos.
   Después, Marcas y Abreviaturas con el mismo criterio (ⓘ donde haya jerga: «ambigua», «contexto»).
4. **Núcleo**: Invitaciones, Catálogo › fichas y sugerencias/altas — jerarquía, textos orientados a la tarea
   («¿qué tengo que decidir acá?»), acciones primarias claras.
5. **Resto**: Catálogo (conflictos, alta), Configuración, ETL, Moderación, Dashboard, Locales, Usuarios,
   Auditoría — tono unificado.

## Qué queda a criterio del implementador
Valores exactos de ancho/espaciados, redacción fina de textos (el dueño corrige al probar), nombres de claves de ayuda.

## Verificación
Navegador integrado contra base descartable (nunca la de desarrollo); `make lint` si se toca algo de backend (no
se espera). Docs: `docs/04-plan-v0.2.md` (corte 27 + qué probar) y `docs/10-roadmap.md`.
