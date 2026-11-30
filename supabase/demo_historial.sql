-- Datos de DEMO para probar el gráfico del historial con años de precios (corte 24).
-- NO es el seed de arranque. Idempotente: se puede correr de nuevo y vuelve a dejar lo mismo.
-- Se borra con `make demo-historial-borrar` (o `make demo-borrar`): todo lleva el prefijo `demo-hist-`.
-- Uso: `make demo-historial [EAN=...] [LAT=... LNG=...]`. Variables: :lat, :lng, :ean.
--
-- Crea 2 locales verificados cerca de (:lat, :lng) con ~5 años de precios del producto :ean
-- (uno cada ~17 días, con inflación y algo de ruido) más precios de los últimos días, para
-- que se vean Semana, Mes, Año y Todo y los promedios por mes y por año.

select exists (select 1 from productos_canonicos where ean = :'ean') as hay_producto \gset
\if :hay_producto
\else
    \echo 'No existe un producto con ese EAN: no se cargó nada.'
    \quit
\endif

delete from precios where local_id in (select id from locales where nombre like 'demo-hist-%');
delete from locales where nombre like 'demo-hist-%';

insert into usuarios (auth_id, alias)
values ('00000000-0000-0000-0000-00000000de40', 'demo-usuario')
on conflict (auth_id) do nothing;

insert into locales (nombre, direccion, ubicacion, verificado) values
    ('demo-hist-Almacén Don Pepe', 'Calle 1', st_setsrid(st_makepoint(:lng + 0.0012, :lat + 0.0008), 4326)::geography, true),
    ('demo-hist-Super Chino',      'Calle 2', st_setsrid(st_makepoint(:lng - 0.0015, :lat - 0.0010), 4326)::geography, true);

-- Un precio cada ~17 días durante 5 años (el último, hace ~3 semanas) y varios de los últimos
-- días. El precio sube ~3 % por mes con un vaivén (seno) para que haya subas y bajas.
insert into precios (producto_canonico_id, local_id, precio, user_id, fecha)
select pc.id, loc.id,
       greatest(10, round(v.base * power(1.03, (1825 - d.dias) / 30.0)
                          * (1 + 0.05 * sin(d.n * v.fase)) / 10) * 10),
       u.id,
       now() - make_interval(days => d.dias) - make_interval(hours => (d.n * 5) % 9)
from (values ('demo-hist-Almacén Don Pepe', 480.0, 1.7),
             ('demo-hist-Super Chino',      455.0, 2.3)) v(nombre, base, fase)
join locales loc on loc.nombre = v.nombre
cross join lateral (
    select n, (1825 - n * 17 - (n * 7) % 6)::int as dias from generate_series(0, 105) n
    union all
    select 1000 + r.i::int, r.dias from unnest(array[0, 1, 3, 6, 11, 18]) with ordinality as r(dias, i)
) d
cross join (select id from productos_canonicos where ean = :'ean') pc
cross join (select id from usuarios where alias = 'demo-usuario') u;
