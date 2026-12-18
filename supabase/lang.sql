-- ScreenX : langue de l'interface mémorisée dans le compte (lot 1.2). À lancer une fois dans « SQL Editor ».
-- Sans cette colonne, la langue reste mémorisée sur chaque appareil seulement.
alter table public.profiles add column if not exists lang text;
alter table public.profiles drop constraint if exists lang_value;
alter table public.profiles add constraint lang_value check (lang is null or lang in ('fr', 'en'));
