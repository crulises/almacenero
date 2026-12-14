-- Misiones (0.2.x, parte B; docs/superpowers/specs/2026-12-08-precios-por-refrescar-design.md).
-- Las misiones se CALCULAN al pedirlas; solo se guardan la reserva por persona y las respuestas.
-- SQL plano, portable a cualquier Postgres.

-- Qué locales aceptan misiones (supermercados y despensas, a criterio del admin).
alter table locales add column misiones_habilitadas boolean not null default false;

-- Multiplicador del puntaje de una misión para los productos de esta categoría (rubro prioritario).
alter table categorias add column prioridad_mision numeric not null default 1
    check (prioridad_mision > 0);

-- Una misión ofrecida a una persona por unas horas, para que dos personas en el mismo local no
-- reciban las mismas. Una fila vencida se reemplaza.
create table mision_reservas (
    id                   uuid primary key default gen_random_uuid(),
    usuario_id           uuid not null references usuarios (id) on delete cascade,
    local_id             uuid not null references locales (id) on delete cascade,
    producto_canonico_id uuid not null references productos_canonicos (id) on delete cascade,
    tipo                 text not null check (tipo in ('sin_precio', 'refrescar', 'validar')),
    vence_en             timestamptz not null,
    created_at           timestamptz not null default now(),
    unique (local_id, producto_canonico_id, tipo)
);
create index mision_reservas_usuario_idx on mision_reservas (usuario_id, local_id);

-- Qué hizo la persona con una misión: métrica y memoria (no volver a ofrecer lo rechazado).
-- `karma` es lo que pagó (para el tope diario). Los usuarios y locales no se borran en uso normal.
create table mision_respuestas (
    id                   uuid primary key default gen_random_uuid(),
    usuario_id           uuid not null references usuarios (id) on delete cascade,
    local_id             uuid not null references locales (id) on delete cascade,
    producto_canonico_id uuid not null references productos_canonicos (id) on delete cascade,
    tipo                 text not null check (tipo in ('sin_precio', 'refrescar', 'validar')),
    respuesta            text not null check (respuesta in ('cumplida', 'rechazada', 'no_encontrado')),
    karma                integer not null default 0 check (karma >= 0),
    created_at           timestamptz not null default now()
);
create index mision_respuestas_local_producto_idx
    on mision_respuestas (local_id, producto_canonico_id, created_at);
create index mision_respuestas_usuario_idx on mision_respuestas (usuario_id, created_at);

-- Solo el backend las toca; PostgREST no tiene que verlas.
alter table mision_reservas enable row level security;
alter table mision_respuestas enable row level security;
