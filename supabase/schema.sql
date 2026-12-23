-- ScreenX : base des comptes (Supabase). À coller une fois dans « SQL Editor » puis « Run ».
-- Chaque personne ne peut lire, créer, modifier ou supprimer que sa propre ligne (règles RLS).

create table if not exists public.profiles (
  user_id    uuid primary key references auth.users(id) on delete cascade,
  watchlist  jsonb not null default '[]'::jsonb,   -- [{id, d (date d'ajout), px (cours à l'ajout)}]
  visits     jsonb not null default '{}'::jsonb,   -- photos des dernières visites pour « Quoi de neuf »
  portfolio  jsonb not null default '{}'::jsonb,   -- portefeuille : {v, u, ops:[{id, t, sid, q, p, f, d}]}
  updated_at timestamptz not null default now(),
  constraint watchlist_is_array check (jsonb_typeof(watchlist) = 'array'),
  constraint watchlist_size     check (jsonb_array_length(watchlist) <= 500),
  constraint visits_size        check (pg_column_size(visits) < 200000),
  constraint portfolio_size     check (pg_column_size(portfolio) < 600000)
);

alter table public.profiles enable row level security;

revoke all on public.profiles from anon;
grant select, insert, update, delete on public.profiles to authenticated;

drop policy if exists "lire son profil" on public.profiles;
drop policy if exists "créer son profil" on public.profiles;
drop policy if exists "modifier son profil" on public.profiles;
drop policy if exists "supprimer son profil" on public.profiles;
create policy "lire son profil"      on public.profiles for select to authenticated using ((select auth.uid()) = user_id);
create policy "créer son profil"     on public.profiles for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "modifier son profil"  on public.profiles for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "supprimer son profil" on public.profiles for delete to authenticated using ((select auth.uid()) = user_id);

-- « Supprimer mon compte » : efface le compte de la personne connectée (et sa ligne, par la cascade).
create or replace function public.delete_my_account() returns void
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null then raise exception 'non connecté'; end if;
  delete from auth.users where id = auth.uid();
end;
$$;
revoke all on function public.delete_my_account() from public, anon;
grant execute on function public.delete_my_account() to authenticated;

-- Base créée avant l'ajout du portefeuille : ajoute la colonne si elle manque (sans effet sinon).
alter table public.profiles add column if not exists portfolio jsonb not null default '{}'::jsonb;

-- Langue de l'interface (lot 1.2) : 'fr' ou 'en', vide tant que la personne n'a rien choisi.
alter table public.profiles add column if not exists lang text;
alter table public.profiles drop constraint if exists lang_value;
alter table public.profiles add constraint lang_value check (lang is null or lang in ('fr', 'en'));

-- Notes, réglages d'alertes et notifications (lot 7) : lancer ensuite supabase/alertes.sql.
