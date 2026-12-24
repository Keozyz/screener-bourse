"""Synchronisation du compte entre appareils (faux Supabase, deux navigateurs séparés) : rien ne se perd, rien ne revient."""
import json
import os
import threading
import time

import pytest
from chrome import ROOT, Chrome, chrome_path
from fake_supa import supa

pytestmark = pytest.mark.skipif(chrome_path() is None or not os.path.exists(os.path.join(ROOT, "web", "index.html")), reason="Chrome ou page absents")
READY = "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('#tab-home .icard')"
OP = "{t:'B',sid:'%s',q:%s,p:100,f:0,d:'2026-01-05'}"


def opened(S, ch, uid="u1", extra="", hash_=""):
    """Page ouverte avec une session déjà enregistrée dans ce navigateur."""
    ch.goto(S.base + "/manifest.webmanifest")
    if uid:
        ch.js("localStorage.setItem('screenx_session',%s)" % json.dumps(json.dumps(S.session(uid))))
    if extra:
        ch.js(extra)
    ch.goto(S.base + "/index.html" + hash_, READY)
    if uid:
        idle(ch)


def idle(ch):
    ch.wait("ACCT.sync&&ACCT.sync!=='…'")


def sync(ch):
    ch.js("acctSync()")


def add(ch, sid, q=1):
    ch.js(f"pfPut([...PF.data.ops,{OP % (sid, q)}]);true")


def sids(ch):
    return sorted(ch.js("PF.data.ops.map(o=>o.sid)"))


def test_portfolio_two_devices_keep_everything():
    with supa() as S, Chrome() as a, Chrome() as b:
        opened(S, a)
        opened(S, b)
        # A ajoute, puis B, resté ouvert sans avoir relu le compte, ajoute aussi
        add(a, "AAPL")
        sync(a)
        add(b, "MC.PA")
        sync(b)
        assert sids(b) == ["AAPL", "MC.PA"]
        sync(a)
        assert sids(a) == ["AAPL", "MC.PA"] == sorted(o["sid"] for o in S.rows["u1"]["portfolio"]["ops"])
        # suppression sur A, modification d'une autre opération sur B : les deux gestes comptent
        a.js("pfPut(PF.data.ops.filter(o=>o.sid!=='AAPL'));true")
        b.js("pfPut(PF.data.ops.map(o=>o.sid==='MC.PA'?{...o,q:7}:o));true")
        sync(a)
        sync(b)
        sync(a)
        assert sids(a) == sids(b) == ["MC.PA"] and a.js("PF.data.ops[0].q") == b.js("PF.data.ops[0].q") == 7
        # même opération modifiée ici puis supprimée là : le geste le plus récent gagne
        a.js("pfPut(PF.data.ops.map(o=>({...o,q:9})));true")
        time.sleep(.01)
        b.js("pfPut([]);true")
        sync(b)
        sync(a)
        assert sids(a) == sids(b) == [] == S.rows["u1"]["portfolio"]["ops"]


def test_portfolio_simultaneous_writes():
    with supa() as S, Chrome() as a, Chrome() as b:
        opened(S, a)
        opened(S, b)
        n = len(S.calls("PATCH"))
        add(a, "AAPL")
        add(b, "MC.PA")
        S.barrier = threading.Barrier(2)
        t = [threading.Thread(target=sync, args=(x,)) for x in (a, b)]
        [x.start() for x in t]
        time.sleep(1.5)
        S.barrier, old = None, S.barrier
        old.abort()
        [x.join() for x in t]
        assert sorted(o["sid"] for o in S.rows["u1"]["portfolio"]["ops"]) == ["AAPL", "MC.PA"]
        assert len(S.calls("PATCH")) - n >= 3  # une écriture refusée, puis refaite
        # rien n'a changé : aucune écriture ; plusieurs demandes en même temps : une seule synchronisation à la fois
        sync(a)
        n = len(S.calls("PATCH"))
        a.js("Promise.all([acctSync(),acctSync(),acctSync()])")
        assert len(S.calls("PATCH")) == n


def test_watchlist_removal_does_not_come_back():
    with supa() as S, Chrome() as a, Chrome() as b:
        wl = "localStorage.setItem('watchlist',JSON.stringify([{id:'AAPL',d:'2026-01-02',px:200},{id:'MC.PA',d:'2026-01-02',px:500},{id:'KO',d:'2026-01-02',px:60}]))"
        opened(S, a, extra=wl)
        opened(S, b)
        ids = lambda c: sorted(c.js("[...WL.keys()]"))
        assert ids(b) == ["AAPL", "KO", "MC.PA"]
        a.js("toggleWL('AAPL');true")
        sync(a)
        sync(b)
        assert ids(a) == ids(b) == ["KO", "MC.PA"]
        # remis après un retrait : il reste, avec sa nouvelle date
        b.js("toggleWL('AAPL');true")
        sync(b)
        sync(a)
        sync(b)
        assert ids(a) == ids(b) == ["AAPL", "KO", "MC.PA"] and a.js("WL.get('AAPL').d") != "2026-01-02"
        # « Vider » se propage, et le tableau du compte ne garde que des titres suivis
        a.js("wlClear();true")
        sync(a)
        sync(b)
        sync(a)
        assert ids(a) == ids(b) == [] == S.rows["u1"]["watchlist"]


def test_another_account_is_not_emptied_by_this_device():
    """Retraits faits avec un compte, puis connexion à un autre compte sur le même appareil : ce dernier garde ses titres."""
    with supa() as S, Chrome() as a:
        S.rows["u2"] = {"user_id": "u2", "watchlist": [{"id": "AAPL", "d": "2026-01-02", "px": 1}], "visits": {}, "portfolio": {}, "alerts": {}, "lang": None, "updated_at": "2026-01-01T00:00:00+00:00"}
        opened(S, a, extra="localStorage.setItem('watchlist',JSON.stringify([{id:'AAPL',d:'2026-01-02',px:1},{id:'KO',d:'2026-01-02',px:1}]))")
        a.js("toggleWL('AAPL');true")
        sync(a)
        a.js("window.confirm=()=>true;acctAction('out')")
        a.js("acctOpen();$('#aEm').value='deux@example.org';$('#aPw').value='Mot-de-passe-2';acctSubmit('in',$('#acctDlg form'))")
        idle(a)
        assert sorted(x["id"] for x in S.rows["u2"]["watchlist"]) == ["AAPL", "KO"]


def test_language_choice_survives_reload():
    with supa() as S, Chrome() as a:
        opened(S, a)
        S.rows["u1"]["lang"] = "fr"
        a.js("setTimeout(()=>setLang('en'),50);true")
        time.sleep(1.5)
        a.wait(READY)
        idle(a)
        time.sleep(1)
        a.wait(READY)
        assert a.js("LANG") == "en" and S.rows["u1"]["lang"] == "en"


def test_outage_keeps_the_session_and_resyncs():
    with supa() as S, Chrome() as a:
        opened(S, a)
        old = "ACCT.s.expires_at=1;acctSave(ACCT.s);true"
        for down, fail in ((True, None), (False, 503), (False, 429)):
            a.js(old)
            S.down, S.fail = down, fail
            a.js("acctSync().catch(()=>{})")
            assert a.js("!!ACCT.s&&!!localStorage.getItem('screenx_session')"), (down, fail)
        add(a, "AAPL")
        S.down, S.fail = False, None
        a.js("dispatchEvent(new Event('online'));true")
        end = time.time() + 6
        while not S.rows["u1"]["portfolio"].get("ops") and time.time() < end:
            time.sleep(.1)
        assert [o["sid"] for o in S.rows["u1"]["portfolio"]["ops"]] == ["AAPL"]
        # jeton déjà renouvelé par un autre onglet : il est repris
        new = S.session("u1")
        a.js(old + ";localStorage.setItem('screenx_session',%s)" % json.dumps(json.dumps(new)))
        a.js("acctSync()")
        assert a.js("ACCT.s.access_token") == new["access_token"]
        # refus réel du jeton : déconnexion
        S.refresh.clear()
        a.js(old)
        a.js("acctSync().catch(()=>{})")
        assert a.js("ACCT.s===null&&localStorage.getItem('screenx_session')===null")


def link(S, uid, kind):
    s = S.session(uid)
    return f"#access_token={s['access_token']}&refresh_token={s['refresh_token']}&expires_in=3600&token_type=bearer&type={kind}"


def test_link_asks_before_connecting():
    wl = "localStorage.setItem('watchlist',JSON.stringify([{id:'AAPL',d:'2026-01-02',px:200}]))"
    with supa() as S, Chrome() as a:
        opened(S, a, uid=None, extra=wl, hash_=link(S, "u2", "magiclink"))
        a.wait("document.querySelector('#acctDlg.open')&&document.querySelector('#acctDlg').textContent.includes('deux@example.org')")
        assert a.js("!ACCT.s&&!localStorage.getItem('screenx_session')&&!location.hash.includes('access_token')")
        assert not S.calls(path="/rest/") and "u2" not in S.rows
        a.js("document.querySelector('#acctDlg [data-acct=\"linkno\"]').click()")
        time.sleep(.5)
        assert a.js("!ACCT.s&&!document.querySelector('#acctDlg.open')") and not S.calls(path="/rest/")
    for kind in ("signup", "recovery"):
        with supa() as S, Chrome() as a:
            opened(S, a, uid=None, hash_=link(S, "u1", kind))
            a.wait("document.querySelector('#acctDlg [data-acct=\"linkok\"]')")
            a.js("document.querySelector('#acctDlg [data-acct=\"linkok\"]').click()")
            idle(a)
            assert a.js("ACCT.s.user.email") == "un@example.org" and "u1" in S.rows
            assert bool(a.js("document.querySelector('#acctDlg [data-aform=\"newpw\"]')&&1")) is (kind == "recovery")


def test_password_change_sends_captcha():
    with supa(captcha="1x00000000000000000000AA") as S, Chrome() as a:
        opened(S, a)
        a.js("capMount=()=>{};CAP.tok='';ACCT.mode='chpw';acctOpen();true")
        assert a.js("!!document.querySelector('#acctDlg form #aCap')")
        fill = "$('#aPwOld').value='Mot-de-passe-1';$('#aPw').value=$('#aPw2').value='Nouvelle-phrase-7';acctSubmit('newpw',$('#acctDlg form'))"
        a.js(fill)
        assert "anti-robot" in a.js("ACCT.err") and S.users["u1"]["pw"] == "Mot-de-passe-1"
        a.js("CAP.tok='OK';" + fill)
        assert a.js("ACCT.err") == "" and S.users["u1"]["pw"] == "Nouvelle-phrase-7"


def test_old_database_without_optional_columns():
    with supa() as S, Chrome() as a:
        S.missing = {"portfolio", "lang", "alerts"}
        opened(S, a, extra="localStorage.setItem('watchlist',JSON.stringify([{id:'AAPL',d:'2026-01-02',px:200}]))")
        assert [x["id"] for x in S.rows["u1"]["watchlist"]] == ["AAPL"] and a.js("ACCT.noPf") is True
