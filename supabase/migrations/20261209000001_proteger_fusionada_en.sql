-- Corte 27, pendiente menor de la parte A: `proteger_estado` no miraba `fusionada_en`, así que
-- se podía cambiar a mano el destino de una fusión (sin pasar por el reclamo). Ahora también
-- exige `app.estado_write = on`, como el estado y la fecha de baja.
create or replace function proteger_estado() returns trigger
language plpgsql as $$
begin
    if tg_op = 'INSERT' then
        if (new.estado <> 'activo' or new.fusionada_en is not null)
           and coalesce(current_setting('app.estado_write', true), '') <> 'on' then
            raise exception 'estado no se puede setear directamente';
        end if;
    elsif (new.estado is distinct from old.estado or new.baja_at is distinct from old.baja_at
           or new.fusionada_en is distinct from old.fusionada_en)
          and coalesce(current_setting('app.estado_write', true), '') <> 'on' then
        raise exception 'estado no se puede modificar directamente';
    end if;
    return new;
end;
$$;
