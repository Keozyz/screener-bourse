"""Export complet des données et suppression du compte (point 14)."""
import json
import os
import re

import pytest

from chrome import ROOT, Chrome, chrome_path
from fake_supa import supa
from test_sync import add, opened, sync

need = pytest.mark.skipif(chrome_path() is None or not os.path.exists(os.path.join(ROOT, "web", "index.html")), reason="Chrome ou page absents")
CATCH = "window.__b=[];URL.createObjectURL=b=>{__b.push(b);return 'blob:x';};HTMLAnchorElement.prototype.click=function(){window.__n=this.download;};true"
NOTE = "WL.set('MC.PA',{id:'MC.PA',d:'2026-12-01',n:'ma note',nd:'2026-12-20T10:00:00.000Z'});saveWL();true"


def _export(ch):
    ch.js(CATCH)
    ch.js("acctOpen();acctAction('data')")
    ch.wait("window.__b.length||ACCT.err")
    return json.loads(ch.js("__b[0].text()"))


@need
def test_export_holds_everything_and_no_secret():
    with supa() as S, Chrome() as a:
        S.push = [{"user_id": "u1", "endpoint": "https://fcm.googleapis.com/fcm/send/un", "created_at": "2026-12-20", "p256dh": "PK", "auth": "AU"},
                  {"user_id": "u2", "endpoint": "https://fcm.googleapis.com/fcm/send/deux", "created_at": "2026-12-20", "p256dh": "PK", "auth": "AU"}]
        opened(S, a, extra="localStorage.setItem('screenx_pf_u2','AUTRE-COMPTE');localStorage.setItem('screener_key_x','CLE-ACCES')")
        a.js(NOTE)
        add(a, "AAPL")
        sync(a)
        x = _export(a)
        assert x["compte"]["email"] == "un@example.org" and x["compte"]["id"] == "u1"
        assert set(S.rows["u1"]) == set(x["compte"]["profil"])                       # toutes les colonnes du compte, y compris les futures
        assert x["compte"]["profil"]["watchlist"][0]["n"] == "ma note" and x["compte"]["profil"]["portfolio"]["ops"][0]["sid"] == "AAPL"
        assert [p["endpoint"][-2:] for p in x["compte"]["abonnements_notifications"]] == ["un"]
        assert x["appareil"]["liste"][0]["n"] == "ma note" and x["appareil"]["portefeuille"]["ops"]
        raw = json.dumps(x)
        assert not re.search(r"\bAT\d|\bRT\d|AUTRE-COMPTE|CLE-ACCES|access_token|p256dh|Mot-de-passe", raw)
        assert re.fullmatch(r"screenx_mes_donnees_\d{4}-\d\d-\d\d\.json", a.js("__n"))


@need
def test_export_during_an_outage_is_refused_not_partial():
    with supa() as S, Chrome() as a:
        opened(S, a)
        S.down = True
        a.js(CATCH)
        a.js("acctOpen();acctAction('data')")
        a.wait("ACCT.err")
        assert a.js("__b.length") == 0


@need
def test_export_works_without_an_account():
    with supa() as S, Chrome() as a:
        opened(S, a, uid=None)
        a.js(NOTE)
        x = _export(a)
        assert "compte" not in x and x["appareil"]["liste"][0]["id"] == "MC.PA"


@need
@pytest.mark.parametrize("wipe", [False, True])
def test_account_deletion_leaves_nothing(wipe):
    with supa() as S, Chrome() as a:
        S.push = [{"user_id": "u1", "endpoint": "e", "created_at": "", "p256dh": "", "auth": ""}]
        opened(S, a)
        a.js(NOTE)
        add(a, "AAPL")
        a.js("alSave({px:7});store.set('push_uid','u1');true")
        sync(a)
        a.js("window.confirm=()=>true;acctOpen();document.getElementById('aWipe').checked=%s;acctAction('del')" % json.dumps(wipe))
        a.wait("ACCT.msg==='Compte supprimé.'||ACCT.err")
        assert "u1" not in S.rows and "u1" not in S.users and not S.push and a.js("ACCT.s") is None
        left = a.js("JSON.stringify(Object.entries(localStorage))")
        assert "un@example.org" not in left and "AAPL" not in left and not re.search(r"screenx_(session|pf_u1|sv_u1|wl_u1)|push_uid", left)
        assert ("ma note" in left) is (not wipe) and a.js("WL.size") == (0 if wipe else 1)
        a.goto(S.base + "/index.html", "window._tbl||document.querySelector('#acctBtn b')")
        assert a.js("WL.size") == (0 if wipe else 1)


def test_every_table_goes_with_the_account():
    sql = "\n".join(open(os.path.join(ROOT, "supabase", f), encoding="utf-8").read() for f in ("schema.sql", "alertes.sql", "filtres.sql"))
    tables = re.findall(r"create table if not exists public\.(\w+) \((.*?)\n\);", sql, re.S)
    assert {t for t, _ in tables} == {"profiles", "push_subs", "push_sent", "push_keys"} and len(re.findall(r"create table", sql)) == 4
    for t, body in tables:
        assert re.search(r"user_id\s+uuid.*references auth\.users\(id\) on delete cascade", body), t
    assert "delete from auth.users where id = auth.uid()" in sql
    rls = open(os.path.join(ROOT, "supabase", "test_rls.sql"), encoding="utf-8").read()
    assert "perform public.delete_my_account()" in rls and all(f"public.{t} where user_id = a" in rls for t, _ in tables)
