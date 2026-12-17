-- Borra la demo colaborativa (`make demo-colaborativo-borrar`, o al volver a correrla).
-- Los locales se llevan sus misiones y votos en cascada.
delete from eventos where datos->>'demo' = 'col';
delete from precios where local_id in (select id from locales where nombre like 'demo-col-%');
delete from locales where nombre like 'demo-col-%';
delete from precios where user_id in (select id from usuarios where alias like 'demo-col-%');
delete from usuarios where alias like 'demo-col-%';
