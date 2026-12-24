-- Datos de DEMO para probar con UN solo celular lo que es compartido: misiones y confirmaciones
-- (cortes 28 y 29). NO es el seed de arranque. Idempotente: volver a correrlo deja lo mismo.
-- Se borra con `make demo-colaborativo-borrar` (o `make demo-borrar`); todo lleva el prefijo `demo-col-`.
-- Uso: `make demo-colaborativo [LAT=... LNG=...]`. Variables: :lat, :lng.
--
-- Deja un súper con misiones habilitadas a ~45 m de (:lat, :lng) y otro local a ~1,3 km, 4 cuentas
-- de demo y 7 productos del catálogo:
--   1, 2  sin precio en el súper, escaneados por 4 personas        -> misión «sin precio»
--   3, 4  precio rojo / amarillo en el súper, escaneados por 4     -> misión «refrescar» y «¿Sigue igual?»
--   5     precio fresco ajeno, sin confirmaciones                   -> «¿Está bien? Sí / No»
--   6     precio fresco ajeno confirmado por otra persona          -> «Confirmado por 1 persona»
--   7     precio rojo ajeno                                         -> «Sí» lo renueva, «No» lo corrige

\i supabase/demo_colaborativo_borrar.sql

insert into usuarios (auth_id, alias, created_at)
select ('00000000-0000-0000-0000-0000000dec' || lpad(n::text, 2, '0'))::uuid,
       'demo-col-' || n, now() - interval '7 days'
from generate_series(1, 4) n
on conflict (auth_id) do nothing;

insert into locales (nombre, direccion, ubicacion, verificado, misiones_habilitadas) values
    ('demo-col-Súper del Barrio', 'Calle 1',
     st_setsrid(st_makepoint(:lng + 0.0003, :lat + 0.0003), 4326)::geography, true, true),
    ('demo-col-Despensa Lejana', 'Calle 2',
     st_setsrid(st_makepoint(:lng + 0.0120, :lat + 0.0030), 4326)::geography, true, false);

create temp table col_prod as
select row_number() over (order by ean)::int as n, id, ean
from (select id, ean from productos_canonicos
      where estado_calidad is distinct from 'descartado' and ean not like '2%'
      order by ean limit 7) p;

-- (producto, local, usuario, precio, hace cuántos días)
insert into precios (producto_canonico_id, local_id, precio, user_id, fecha)
select p.id, l.id, 1000 + p.n * 100, u.id, now() - make_interval(days => v.dias)
from (values
    (1, 'Despensa Lejana', 1, 1),
    (2, 'Despensa Lejana', 1, 1),
    (3, 'Despensa Lejana', 1, 1),
    (3, 'Súper del Barrio', 1, 30),
    (4, 'Despensa Lejana', 2, 1),
    (4, 'Súper del Barrio', 2, 12),
    (5, 'Súper del Barrio', 3, 1),
    (6, 'Súper del Barrio', 3, 3),
    (6, 'Súper del Barrio', 4, 1),
    (7, 'Súper del Barrio', 4, 30)
) v(n, local, usuario, dias)
join col_prod p on p.n = v.n
join locales l on l.nombre = 'demo-col-' || v.local
join usuarios u on u.alias = 'demo-col-' || v.usuario;

-- Quién escaneó qué: 4 personas distintas por producto 1 a 4 (el mínimo para ser misión es 3).
insert into eventos (tipo, usuario_id, entidad, entidad_ref, datos, ocurrio_en)
select 'producto.escaneado', u.id, 'producto', p.ean,
       jsonb_build_object('ean', p.ean, 'encontrado', true, 'demo', 'col'),
       now() - interval '1 day'
from col_prod p
join usuarios u on u.alias like 'demo-col-%'
where p.n <= 4;

\echo 'Listo: «demo-col-Súper del Barrio» a ~45 m de acá, con misiones habilitadas.'
