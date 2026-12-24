-- ScreenX, lot 7 : notes de « Ma liste », réglages d'alertes et notifications sur le téléphone.
-- À lancer une fois dans « SQL Editor », après schema.sql. Peut être relancé sans risque.

begin;

-- ---------------------------------------------------------------- notes (dans profiles.watchlist : n = texte, nd = date, np = cours)
create or replace function public.wl_notes_ok(w jsonb) returns boolean
language sql immutable set search_path = '' as $$
  select case when jsonb_typeof(w) <> 'array' then false else (
    select coalesce(bool_and(e -> 'n' is null or (jsonb_typeof(e -> 'n') = 'string' and char_length(e ->> 'n') <= 500)), true)
    from jsonb_array_elements(w) as x(e)) end;
$$;

alter table public.profiles drop constraint if exists watchlist_notes;
alter table public.profiles add constraint watchlist_notes
  check (public.wl_notes_ok(watchlist) and pg_column_size(watchlist) < 1500000);

-- Un appareil resté sur l'ancienne version du site renvoie la liste sans les notes, ou avec une note plus ancienne :
-- la note la plus récente est gardée. Une note effacée est envoyée vide avec sa date, donc bien effacée.
create or replace function public.keep_notes() returns trigger
language plpgsql set search_path = '' as $$
begin
  if jsonb_typeof(new.watchlist) = 'array' and jsonb_typeof(old.watchlist) = 'array' then
    select coalesce(jsonb_agg(
             case when o.v is not null and jsonb_typeof(x.v) = 'object'
                       and coalesce(x.v ->> 'nd', '') collate "C" < (o.v ->> 'nd') collate "C"
                  then (x.v - 'n' - 'nd' - 'np') || jsonb_strip_nulls(jsonb_build_object('n', o.v -> 'n', 'nd', o.v -> 'nd', 'np', o.v -> 'np'))
                  else x.v end order by x.i), '[]'::jsonb)
      into new.watchlist
      from jsonb_array_elements(new.watchlist) with ordinality as x(v, i)
      left join lateral (select p.v from jsonb_array_elements(old.watchlist) as p(v)
                          where p.v ->> 'id' = x.v ->> 'id' and p.v ->> 'nd' is not null limit 1) o on true;
  end if;
  return new;
end;
$$;
drop trigger if exists keep_notes on public.profiles;
create trigger keep_notes before update of watchlist on public.profiles for each row execute function public.keep_notes();

-- ---------------------------------------------------------------- réglages d'alertes (chacun ne voit que sa ligne : règles RLS de profiles)
-- langue des messages (déjà ajoutée par lang.sql sur certaines bases)
alter table public.profiles add column if not exists lang text;
alter table public.profiles drop constraint if exists lang_value;
alter table public.profiles add constraint lang_value check (lang is null or lang in ('fr', 'en'));

alter table public.profiles add column if not exists alerts jsonb not null default '{}'::jsonb;
alter table public.profiles drop constraint if exists alerts_ok;
alter table public.profiles add constraint alerts_ok check (jsonb_typeof(alerts) = 'object' and pg_column_size(alerts) < 60000);

grant select on public.profiles to service_role;  -- lu par la fonction d'envoi

-- ---------------------------------------------------------------- abonnements aux notifications, un par appareil
create table if not exists public.push_subs (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null default auth.uid() references auth.users(id) on delete cascade,
  endpoint   text not null,
  p256dh     text not null,
  auth       text not null,
  created_at timestamptz not null default now(),
  constraint push_one      unique (user_id, endpoint),
  -- seulement les services de notification des navigateurs : la fonction n'appelle jamais une autre adresse
  constraint push_endpoint check (length(endpoint) <= 1000 and endpoint ~
    '^https://(fcm\.googleapis\.com|([a-z0-9-]+\.)*push\.apple\.com|([a-z0-9-]+\.)*push\.services\.mozilla\.com|([a-z0-9-]+\.)*notify\.windows\.com)/'),
  constraint push_keys_ok  check (p256dh ~ '^[A-Za-z0-9_-]{87}=?$' and auth ~ '^[A-Za-z0-9_-]{22}(==)?$')
);
alter table public.push_subs enable row level security;
revoke all on public.push_subs from anon, authenticated;
grant select, delete on public.push_subs to authenticated;
grant insert (user_id, endpoint, p256dh, auth) on public.push_subs to authenticated;
grant select, insert, update, delete on public.push_subs to service_role;

drop policy if exists "lire ses abonnements" on public.push_subs;
drop policy if exists "créer son abonnement" on public.push_subs;
drop policy if exists "supprimer ses abonnements" on public.push_subs;
create policy "lire ses abonnements"      on public.push_subs for select to authenticated using ((select auth.uid()) = user_id);
create policy "créer son abonnement"      on public.push_subs for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "supprimer ses abonnements" on public.push_subs for delete to authenticated using ((select auth.uid()) = user_id);

create or replace function public.push_limit() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  perform pg_advisory_xact_lock(hashtextextended(new.user_id::text, 7));
  -- un appareil déjà connu se représente à chaque visite : la contrainte d'unicité l'ignore ensuite
  if not exists (select 1 from public.push_subs s where s.user_id = new.user_id and s.endpoint = new.endpoint)
     and (select count(*) from public.push_subs s where s.user_id = new.user_id) >= 10 then
    raise exception 'trop d''appareils abonnés';
  end if;
  return new;
end;
$$;
revoke all on function public.push_limit() from public, anon, authenticated;
drop trigger if exists push_limit on public.push_subs;
create trigger push_limit before insert on public.push_subs for each row execute function public.push_limit();

-- ---------------------------------------------------------------- envois : 5 par jour et par personne, jamais deux fois la même alerte
-- Réservé à la fonction d'envoi : aucune règle RLS, donc aucun accès pour les visiteurs, connectés ou non.
create table if not exists public.push_sent (
  user_id uuid not null references auth.users(id) on delete cascade,
  day     date not null,
  n       smallint not null check (n between 1 and 5),  -- la base elle-même refuse un sixième envoi
  at      timestamptz not null default now(),
  primary key (user_id, day, n)
);
create table if not exists public.push_keys (
  user_id uuid not null references auth.users(id) on delete cascade,
  key     text not null check (length(key) <= 120),
  at      timestamptz not null default now(),
  primary key (user_id, key)
);
alter table public.push_sent enable row level security;
alter table public.push_keys enable row level security;
revoke all on public.push_sent, public.push_keys from anon, authenticated;
grant select, insert, delete on public.push_sent, public.push_keys to service_role;

-- Réserve un envoi : rend son rang du jour (1 à 5), ou 0 si le plafond est atteint ou si l'une des alertes est déjà partie.
create or replace function public.push_claim(p_user uuid, p_keys text[]) returns int
language plpgsql security definer set search_path = '' as $$
declare
  d date := (now() at time zone 'Europe/Paris')::date;
  k int;
begin
  perform pg_advisory_xact_lock(hashtextextended(p_user::text, 7));
  if exists (select 1 from public.push_keys s where s.user_id = p_user and s.key = any (p_keys)) then return 0; end if;
  select coalesce(max(s.n), 0) + 1 into k from public.push_sent s where s.user_id = p_user and s.day = d;
  if k > 5 then return 0; end if;
  insert into public.push_sent (user_id, day, n) values (p_user, d, k);
  insert into public.push_keys (user_id, key) select p_user, u from (select distinct unnest(p_keys) as u) t;
  return k;
end;
$$;
revoke all on function public.push_claim(uuid, text[]) from public, anon, authenticated;
grant execute on function public.push_claim(uuid, text[]) to service_role;

notify pgrst, 'reload schema';

commit;
