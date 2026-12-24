-- Los votos (validaciones) son de un precio: si el precio se borra (panel, datos de demo), se van con él.
-- Hasta la parte C nadie escribía esta tabla, así que no hacía falta.
alter table validaciones drop constraint validaciones_precio_id_fkey;
alter table validaciones
    add constraint validaciones_precio_id_fkey
    foreign key (precio_id) references precios (id) on delete cascade;
