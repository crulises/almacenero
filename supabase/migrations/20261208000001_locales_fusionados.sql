-- Corte 27 (2.ª tanda) — Locales fusionados.
-- Fusionar dos locales ya no borra el de origen: lo deja marcado como «fusionado» en el que se
-- quedó (`fusionado_en`). Sus precios, ítems y vínculos con el ETL pasan al destino igual que antes;
-- el origen deja de verse en la app, no acepta precios nuevos y en el panel aparece con ese estado.
alter table locales add column fusionado_en uuid references locales (id) on delete restrict;
alter table locales add constraint locales_no_se_fusiona_consigo check (fusionado_en is distinct from id);
create index locales_fusionado_en_idx on locales (fusionado_en) where fusionado_en is not null;
