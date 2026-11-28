-- Acontecimientos en el gráfico del historial y categorías (corte 23).
-- Diseño: docs/superpowers/specs/2026-11-28-acontecimientos-design.md
-- Un acontecimiento es un hecho con fecha («Aumento de combustibles 30%») que la app dibuja como
-- una línea vertical. Global si no tiene categorías; acotado si las tiene.
-- «Categoría» y «rubro» son el mismo concepto (plano, sin árbol).

-- ------------------------------------------------------------------ categorias
create table categorias (
    id        uuid primary key default gen_random_uuid(),
    nombre    text not null check (length(nombre) between 1 and 60),
    creado_en timestamptz not null default now()      -- UTC (Doc 2, «Tiempo y zona horaria»)
);
-- Sin distinguir mayúsculas: «Lácteos» y «LÁCTEOS» son la misma categoría.
create unique index categorias_nombre_unico on categorias (lower(nombre));

-- Un producto puede tener varias categorías (muchos a muchos). Todavía nadie las asigna en
-- masa (corte 25); al borrar el producto o la categoría, la unión se va con él.
create table productos_categorias (
    producto_id  uuid not null references productos_canonicos (id) on delete cascade,
    categoria_id uuid not null references categorias (id) on delete cascade,
    primary key (producto_id, categoria_id)
);
create index productos_categorias_categoria_idx on productos_categorias (categoria_id);

-- -------------------------------------------------------------- acontecimientos
create table acontecimientos (
    id             uuid primary key default gen_random_uuid(),
    -- Día calendario local, no un instante: la app lo dibuja a la medianoche local de ese día.
    fecha          date not null,
    texto          text not null check (length(texto) between 1 and 120),
    activo         boolean not null default true,
    creado_por     uuid references usuarios (id) on delete set null,
    creado_en      timestamptz not null default now(),
    actualizado_en timestamptz not null default now()
);
create index acontecimientos_fecha_idx on acontecimientos (fecha);

-- Sin filas aquí = global. `restrict`: borrar una categoría que acota acontecimientos
-- los volvería globales sin aviso (antimeta del diseño); el backend responde 409.
create table acontecimientos_categorias (
    acontecimiento_id uuid not null references acontecimientos (id) on delete cascade,
    categoria_id      uuid not null references categorias (id) on delete restrict,
    primary key (acontecimiento_id, categoria_id)
);
create index acontecimientos_categorias_categoria_idx on acontecimientos_categorias (categoria_id);

-- Categoría de prueba (corte 23): `make categoria-quesos` le asigna los quesos del catálogo.
insert into categorias (nombre) values ('Lácteos y refrigerados') on conflict do nothing;

-- El rastro de auditoría del panel acepta las entidades nuevas.
alter table auditoria_admin drop constraint auditoria_admin_entidad_check;
alter table auditoria_admin add constraint auditoria_admin_entidad_check
    check (entidad in ('local', 'precio', 'config', 'producto', 'conflicto', 'usuario',
                       'invitacion', 'sugerencia', 'etl', 'categoria', 'acontecimiento'));
