-- ScreenX : filtres, vues et seuils de cours enregistrés dans le compte. À lancer une fois dans « SQL Editor », après alertes.sql.
-- Peut être relancé sans risque : la colonne est seulement ajoutée, aucune donnée existante n'est touchée.
-- La colonne suit les règles RLS de profiles (chacun ne voit que sa ligne) et disparaît avec le compte.
alter table public.profiles add column if not exists saved jsonb not null default '{}'::jsonb;
alter table public.profiles drop constraint if exists saved_ok;
alter table public.profiles add constraint saved_ok check (jsonb_typeof(saved) = 'object' and pg_column_size(saved) < 200000);
notify pgrst, 'reload schema';
