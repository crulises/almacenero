-- Clasificación del catálogo (corte 25).
-- Diseño: docs/superpowers/specs/2026-11-30-clasificacion-catalogo-design.md
-- Un moderador puede sugerir categorías al dar de alta (o corregir) un producto. Van en una columna
-- propia, no dentro de `cambios`: ese JSON se trata como columnas de `productos_canonicos`.
-- Son ids de `categorias` pero sin FK: una categoría puede borrarse entre que se sugiere y se
-- aprueba, y en ese caso el admin la ignora (y lo deja dicho en la nota) en vez de trabarse.
alter table sugerencias_catalogo
    add column categoria_ids uuid[] not null default '{}';

-- Una sugerencia puede ser solo de categorías: `cambios` puede quedar vacío si hay categorías.
alter table sugerencias_catalogo drop constraint sugerencias_catalogo_cambios_check;
alter table sugerencias_catalogo add constraint sugerencias_catalogo_cambios_check check (
    jsonb_typeof(cambios) = 'object'
    and (cambios <> '{}'::jsonb or cardinality(categoria_ids) > 0)
    and (cambios - array['nombre', 'marca', 'tamano_valor', 'tamano_unidad',
                         'pack_cantidad', 'presentacion']) = '{}'::jsonb);
