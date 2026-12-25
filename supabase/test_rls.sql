-- ScreenX : contrôle des règles d'accès du lot 7, à lancer dans « SQL Editor » après alertes.sql.
-- Crée deux utilisateurs fictifs, vérifie que chacun ne voit que ses données, puis annule tout.
-- Le script se termine TOUJOURS par une erreur, c'est voulu (c'est elle qui annule) :
--   « CONTROLES REUSSIS » : tout va bien.      « ECHEC … » : une règle ne protège pas comme prévu.
do $$
declare
  a uuid := gen_random_uuid();
  b uuid := gen_random_uuid();
  ep text := 'https://fcm.googleapis.com/fcm/send/test-';
  pk text := repeat('A', 87);
  au text := repeat('A', 22);
  n  int;
  i  int;
begin
  insert into auth.users (id, aud, role, email) values
    (a, 'authenticated', 'authenticated', 'a-' || a || '@example.invalid'),
    (b, 'authenticated', 'authenticated', 'b-' || b || '@example.invalid');

  -- utilisateur A
  execute 'set local role authenticated';
  perform set_config('request.jwt.claims', json_build_object('sub', a, 'role', 'authenticated')::text, true);
  perform set_config('request.jwt.claim.sub', a::text, true);
  insert into public.push_subs (user_id, endpoint, p256dh, auth) values (a, ep || 'a', pk, au);
  insert into public.profiles (user_id, watchlist, alerts) values
    (a, '[{"id":"AAPL","n":"ma note","nd":"2026-12-20T10:00:00.000Z","np":200}]', '{"v":1}');
  select count(*) into n from public.push_subs;
  if n <> 1 then raise exception 'ECHEC 1 : A devrait voir son abonnement (% ligne)', n; end if;
  begin
    insert into public.push_subs (user_id, endpoint, p256dh, auth) values (a, 'https://exemple.com/x', pk, au);
    raise exception 'ECHEC 2 : adresse hors service de notification acceptée';
  exception when check_violation then null; end;
  begin
    update public.profiles set watchlist = jsonb_build_array(jsonb_build_object('id', 'AAPL', 'n', repeat('x', 501), 'nd', '2026-12-21T10:00:00.000Z'));
    raise exception 'ECHEC 3 : note de plus de 500 caractères acceptée';
  exception when check_violation then null; end;
  -- appareil resté sur l'ancienne version : la note est gardée
  update public.profiles set watchlist = '[{"id":"AAPL","d":"2026-12-01"}]';
  if (select watchlist -> 0 ->> 'n' from public.profiles) is distinct from 'ma note' then raise exception 'ECHEC 4 : note perdue'; end if;
  -- note effacée volontairement : bien effacée
  update public.profiles set watchlist = '[{"id":"AAPL","n":"","nd":"2026-12-22T10:00:00.000Z"}]';
  if (select watchlist -> 0 ->> 'n' from public.profiles) is distinct from '' then raise exception 'ECHEC 5 : note effacée revenue'; end if;

  -- utilisateur B : ne voit, ne crée et n'efface rien chez A
  perform set_config('request.jwt.claims', json_build_object('sub', b, 'role', 'authenticated')::text, true);
  perform set_config('request.jwt.claim.sub', b::text, true);
  select count(*) into n from public.push_subs;
  if n <> 0 then raise exception 'ECHEC 6 : B lit les abonnements de A'; end if;
  select count(*) into n from public.profiles;
  if n <> 0 then raise exception 'ECHEC 7 : B lit le profil de A'; end if;
  delete from public.push_subs;
  begin
    insert into public.push_subs (user_id, endpoint, p256dh, auth) values (a, ep || 'b', pk, au);
    raise exception 'ECHEC 8 : B crée un abonnement au nom de A';
  exception when insufficient_privilege then null; end;
  begin
    perform 1 from public.push_sent;
    raise exception 'ECHEC 9 : B lit le journal des envois';
  exception when insufficient_privilege then null; end;
  begin
    perform public.push_claim(a, array['x']);
    raise exception 'ECHEC 10 : B peut réserver un envoi';
  exception when insufficient_privilege then null; end;

  -- visiteur non connecté
  execute 'set local role anon';
  begin
    perform 1 from public.push_subs;
    raise exception 'ECHEC 11 : un visiteur non connecté lit les abonnements';
  exception when insufficient_privilege then null; end;

  -- plafond et doublons, avec les droits de la fonction d'envoi
  execute 'set local role service_role';
  select count(*) into n from public.push_subs where user_id = a;
  if n <> 1 then raise exception 'ECHEC 12 : B a effacé l''abonnement de A'; end if;
  for i in 1..5 loop
    if public.push_claim(a, array['test|' || i]) <> i then raise exception 'ECHEC 13 : envoi % refusé', i; end if;
  end loop;
  if public.push_claim(a, array['test|6']) <> 0 then raise exception 'ECHEC 14 : sixième envoi accepté'; end if;
  if public.push_claim(b, array['test|1']) <> 1 or public.push_claim(b, array['test|1']) <> 0 then raise exception 'ECHEC 15 : doublon accepté'; end if;

  -- « Supprimer mon compte » : A efface tout ce qui le concerne, rien chez B
  execute 'set local role authenticated';
  perform set_config('request.jwt.claims', json_build_object('sub', a, 'role', 'authenticated')::text, true);
  perform set_config('request.jwt.claim.sub', a::text, true);
  perform public.delete_my_account();
  reset role;
  select (select count(*) from auth.users where id = a) + (select count(*) from public.profiles where user_id = a) + (select count(*) from public.push_subs where user_id = a)
       + (select count(*) from public.push_sent where user_id = a) + (select count(*) from public.push_keys where user_id = a) into n;
  if n <> 0 then raise exception 'ECHEC 16 : % ligne(s) de A restent après la suppression du compte', n; end if;
  if (select count(*) from auth.users where id = b) <> 1 or (select count(*) from public.push_sent where user_id = b) <> 1 then raise exception 'ECHEC 17 : la suppression de A a touché B'; end if;

  raise exception 'CONTROLES REUSSIS (17 sur 17). Cette erreur est voulue : elle annule les donnees de test.';
end;
$$;
