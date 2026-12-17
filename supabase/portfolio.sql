-- ScreenX : ajout du portefeuille à une base de comptes déjà créée. À lancer une fois dans « SQL Editor ».
alter table public.profiles add column if not exists portfolio jsonb not null default '{}'::jsonb;
alter table public.profiles drop constraint if exists portfolio_size;
alter table public.profiles add constraint portfolio_size check (pg_column_size(portfolio) < 600000);
