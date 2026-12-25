"""Bug bounty du 25 décembre 2026 : chaque test reproduit une faille ou un bug trouvé, puis vérifie sa correction."""
import datetime as dt
import functools
import http.server
import json
import os
import re
import threading
import time

import pytest

import encrypt_page as E
import freshness as FR
from chrome import ROOT, Chrome, chrome_path
from fake_supa import supa
from jsengine import TPL, block, run
from test_sync import READY, add, idle, opened, sids, sync

need = pytest.mark.skipif(chrome_path() is None or not os.path.exists(os.path.join(ROOT, "web", "index.html")), reason="Chrome ou page absents")
JS = block("SERIES") + "\n" + block("PF")
PW = "phrase de test assez longue"


# ------------------------------------------------------------------ page de mot de passe
class _Site(http.server.SimpleHTTPRequestHandler):
    down = False

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith("/app.bin") and _Site.down:
            return self.send_error(503)
        return super().do_GET()


@pytest.fixture()
def site(tmp_path):
    src, dst = tmp_path / "web", tmp_path / "site"
    src.mkdir()
    (src / "index.html").write_text('<!DOCTYPE html><html><head><meta http-equiv="Content-Security-Policy" content="connect-src \'self\' https://*.supabase.co"></head>'
                                    '<body><p id="ok">ouvert</p><script>const ENC=/*__ENC__*/false;const SUPA=/*__SUPA__*/null;</script></body></html>', encoding="utf-8")
    E.encrypt_site(str(src), str(dst), PW)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Site, directory=str(dst)))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    _Site.down = False
    yield f"http://127.0.0.1:{srv.server_address[1]}/index.html"
    srv.shutdown()
    srv.server_close()


def _enter(ch, pw, remember=False):
    ch.js(f"document.getElementById('p').value={json.dumps(pw)};document.getElementById('r').checked={json.dumps(remember)};document.getElementById('b').click();true")


KEY = "Object.keys(localStorage).filter(k=>/^screener_key_/.test(k)).length"


@need
def test_outage_is_not_a_wrong_password_and_keeps_the_device(site):
    with Chrome() as ch:
        ch.goto(site)
        _enter(ch, PW, True)
        ch.wait("document.getElementById('ok')")
        assert ch.js(KEY) == 1
        _Site.down = True      # publication en cours ou réseau coupé : l'appareil reste mémorisé
        ch.goto(site)
        ch.wait("document.getElementById('e')&&document.getElementById('e').textContent")
        assert ch.js(KEY) == 1 and "incorrect" not in ch.js("document.getElementById('e').textContent").lower()
        _enter(ch, PW)         # bon mot de passe pendant la panne : ni « incorrect », ni attente
        ch.wait("!document.getElementById('b').disabled")
        assert "incorrect" not in ch.js("document.getElementById('e').textContent").lower() and not ch.js("localStorage.getItem('screener_fail')")
        _Site.down = False
        ch.goto(site)
        ch.wait("document.getElementById('ok')")


@need
def test_wrong_password_is_never_remembered(site):
    with Chrome() as ch:
        ch.goto(site)
        _enter(ch, "un mauvais mot de passe", True)
        ch.wait("/incorrect/i.test(document.getElementById('e').textContent)")
        assert ch.js(KEY) == 0


# ------------------------------------------------------------------ politique de sécurité du contenu
@need
def test_csp_blocks_exfiltration(tmp_path, monkeypatch):
    csp = re.search(r'Content-Security-Policy" content="([^"]+)"', TPL).group(1)
    assert re.search(r"img-src 'self' data:(;|$)", csp)      # aucune image distante : une injection ne peut pas envoyer de données par ce biais
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "index.html").write_text(open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8").read(), encoding="utf-8")
    for url, want in (("https://abcd1234.supabase.co", "connect-src 'self' https://abcd1234.supabase.co;"), ("", "connect-src 'self';")):
        monkeypatch.setenv("SUPABASE_URL", url)
        monkeypatch.setenv("SUPABASE_ANON_KEY", "sb_publishable_" + "x" * 30 if url else "")
        E.encrypt_site(str(tmp_path / "web"), str(tmp_path / "site"), PW)
        html = E.decrypt_blob(E.derive(PW, E.site_salt()), (tmp_path / "site" / "app.bin").read_bytes()).decode()
        assert want in html and "https://*.supabase.co" not in html


# ------------------------------------------------------------------ comptes
def test_link_cannot_display_foreign_text():
    js = block("ACCT")
    r = run("const nul=v=>v==null;" + js, "authHash('#error=x&error_description=Compte+bloqu%C3%A9+appelez+le+0800')")
    assert "0800" not in r["error"] and r["error"]


NOTE = "localStorage.setItem('watchlist',JSON.stringify([{id:'KO',d:'2026-01-02',px:1,n:'secret de un',nd:'2026-01-02T10:00:00.000Z'}]))"
U2 = {"user_id": "u2", "watchlist": [{"id": "AAPL", "d": "2026-01-02", "px": 1}], "visits": {}, "portfolio": {}, "alerts": {}, "lang": None, "updated_at": "2026-01-01T00:00:00+00:00"}
LOGIN2 = "acctOpen();$('#aEm').value='deux@example.org';$('#aPw').value='Mot-de-passe-2';acctSubmit('in',$('#acctDlg form'))"


@need
def test_notes_do_not_leak_into_another_account():
    with supa() as S, Chrome() as a:
        S.rows["u2"] = json.loads(json.dumps(U2))
        opened(S, a, extra=NOTE)
        a.js("alSave({priv:1});true")
        sync(a)
        a.js("window.__q=[];window.confirm=t=>{__q.push(t);return false;};acctAction('out')")
        a.js(LOGIN2)
        idle(a)
        assert "secret de un" not in json.dumps(S.rows["u2"]) and [x["id"] for x in S.rows["u2"]["watchlist"]] == ["AAPL"]
        assert a.js("[...WL.keys()]") == ["AAPL"] and len(a.js("__q")) == 1
        assert not S.rows["u2"]["alerts"].get("priv")            # réglages d'alertes de l'autre personne : jamais repris
        assert "secret de un" in json.dumps(S.rows["u1"])        # rien de perdu pour la première


@need
def test_unsynced_list_is_kept_for_its_owner():
    with supa() as S, Chrome() as a:
        S.rows["u2"] = json.loads(json.dumps(U2))
        opened(S, a)
        S.fail = 503
        a.js("toggleWL('KO');true")
        a.js("window.confirm=()=>false;acctAction('out')")       # sortie pendant une panne : liste pas encore enregistrée
        S.fail = None
        a.js(LOGIN2)
        idle(a)
        assert a.js("[...WL.keys()]") == ["AAPL"]
        a.js("acctAction('out')")
        a.js(LOGIN2.replace("deux@", "un@").replace("passe-2", "passe-1"))
        idle(a)
        assert [x["id"] for x in S.rows["u1"]["watchlist"]] == ["KO"] and a.js("[...WL.keys()]") == ["KO"]


@need
def test_second_tab_follows_the_account():
    """Un onglet resté sur l'ancien compte ne déconnecte pas le nouveau et n'écrit rien dans l'ancien."""
    with supa() as S, Chrome() as a:
        S.rows["u2"] = json.loads(json.dumps(U2))
        opened(S, a)
        s2 = S.session("u2")
        S.refresh = {k: v for k, v in S.refresh.items() if v == "u2"}   # compte 1 déconnecté dans l'autre onglet
        S.access = {k: v for k, v in S.access.items() if v[0] == "u2"}
        a.js("localStorage.setItem('screenx_session',%s);localStorage.setItem('watchlist',JSON.stringify([{id:'AAPL',d:'2026-01-02',px:1}]));true" % json.dumps(json.dumps(s2)))
        a.js("acctSync().catch(()=>{})")
        assert a.js("(JSON.parse(localStorage.getItem('screenx_session')||'{}').user||{}).id") == "u2"
        a.js("setTimeout(()=>dispatchEvent(new StorageEvent('storage',{key:'screenx_session',newValue:localStorage.getItem('screenx_session')})),50);true")
        time.sleep(1.5)
        a.wait(READY)
        idle(a)
        assert a.js("ACCT.s.user.id") == "u2" and "AAPL" not in json.dumps(S.rows["u1"]["watchlist"])


@need
def test_session_revoked_while_signing_out():
    with supa() as S, Chrome() as a:
        opened(S, a)
        S.access.clear()
        S.refresh.clear()
        a.js("toggleWL('KO');true")
        a.js("acctAction('out')")
        assert a.js("ACCT.s===null&&ACCT.msg!==''&&localStorage.getItem('wl_unsaved')") == "u1"


@need
def test_browser_dialogs_follow_the_language():
    with supa() as S, Chrome() as a:
        a.goto(S.base + "/manifest.webmanifest")
        a.js("localStorage.setItem('lang','en');true")
        a.goto(S.base + "/index.html", READY)
        for t in re.findall(r"confirm\((?:'([^'+]+)'\)|\"([^\"]+)\"\))", TPL):
            assert not a.js("I18N_FR.test(tr(%s))" % json.dumps(t[0] or t[1])), t
        assert a.js("tr('Supprimer cette opération (achat de 10 '+dv('KO')+' du '+dfr('2026-01-05')+') ?')").startswith("Delete this transaction (purchase of 10")
        assert "native code" not in a.js("String(window.confirm)")


BAD = [None, 0, "x", [], {}, [None, 1, "x", {}, {"id": 5}, {"id": "__proto__"}, {"id": "constructor", "d": 5, "px": "a"}, {"id": "AAPL", "n": {"a": 1}, "nd": "<img src=x onerror=window.__pwn=1>"}],
       {"ops": [None, 1, {"id": "__proto__", "t": "B", "sid": "AAPL", "q": "1e400", "p": 1, "d": "2025-01-01"}, {"id": "<img src=x onerror=window.__pwn=1>", "t": "B", "sid": "<img src=x onerror=window.__pwn=1>", "q": 1, "p": 1, "d": "2025-01-01"}],
        "del": {"__proto__": 5, "a": "b"}, "u": "z", "by": {"__proto__": {"mv": 5}}, "tz": "'\"><script>window.__pwn=1</script>", "cur": 5, "base": "x", "wl": {"AAPL": "x", "__proto__": [1, 2]}}]


@need
@pytest.mark.parametrize("col", ["watchlist", "portfolio", "visits", "alerts"])
def test_corrupted_account_never_breaks_the_page(col):
    """Ligne du compte abîmée ou piégée : la page démarre, chaque écran s'affiche, aucun code n'est exécuté."""
    with supa() as S, Chrome() as a:
        for v in BAD:
            S.rows["u1"] = {**json.loads(json.dumps(U2)), "user_id": "u1", col: v}
            a.goto(S.base + "/manifest.webmanifest")
            a.js("localStorage.clear();localStorage.setItem('screenx_session',%s);true" % json.dumps(json.dumps(S.session("u1"))))
            a.goto(S.base + "/index.html", READY)
            idle(a)
            r = a.js("(()=>{const out=[];for(const t of ['pf','wn','al','list','cal','divs'])try{switchTab(t);}catch(e){out.push(t+' '+e.message);}for(const k of PFT.map(x=>x[0]))try{st.pft=k;switchTab('pf');}catch(e){out.push(k+' '+e.message);}return out;})()")
            assert r == [] and not a.js("!!window.__pwn||!!({}).mv"), (col, v, r)


# ------------------------------------------------------------------ portefeuille
def test_impossible_dates_are_refused():
    r = run(JS, "pfNorm({ops:[{id:'a',t:'B',sid:'X',q:1,p:1,d:'2025-13-45'},{id:'b',t:'B',sid:'X',q:1,p:1,d:'2025-02-31'},{id:'c',t:'B',sid:'X',q:1,p:1,d:'2024-02-29'}]}).ops.map(o=>o.id)")
    assert r == ["c"]
    r = run(JS, "pfCsvParse('date;type;titre;q;p\\n12/31/2025;achat;X;1;1\\n31/02/2025;achat;X;1;1\\n31/12/2099;achat;X;1;1\\n28/02/2025;achat;X;1;1',()=>({id:'X'}))")
    assert len(r["ops"]) == 1 and len(r["errs"]) == 3


def test_same_day_sale_listed_before_its_purchase():
    r = run(JS, "pfPositions([{id:'v',t:'S',sid:'X',q:10,p:12,f:0,d:'2026-01-05'},{id:'a',t:'B',sid:'X',q:10,p:10,f:0,d:'2026-01-05'}]).X")
    assert r["q"] == 0 and abs(r["real"] - 20) < 1e-9 and not r["over"]
    # titre déjà détenu, vendu puis racheté le même jour : l'ordre de saisie reste respecté
    r = run(JS, "pfPositions([{t:'B',sid:'X',q:10,p:10,f:0,d:'2026-01-02'},{t:'S',sid:'X',q:10,p:15,f:0,d:'2026-01-05'},{t:'B',sid:'X',q:10,p:15,f:0,d:'2026-01-05'}]).X")
    assert abs(r["real"] - 50) < 1e-9 and abs(r["cost"] - 150) < 1e-9
    r = run(JS, "pfPositions([{t:'S',sid:'X',q:5,p:15,f:0,d:'2026-01-05'},{t:'B',sid:'X',q:3,p:10,f:0,d:'2026-01-05'}]).X")
    assert r["over"]  # vraie vente à découvert : toujours signalée


def test_csv_with_commas_inside_quotes():
    r = run(JS, "pfCsvParse('date,type,titre,quantité,prix,frais\\n2025-03-14,buy,\"X\",\"1,000\",\"1,234.50\",\"0\"',s=>s==='X'?{id:'X'}:null)")
    assert not r["errs"] and r["ops"][0]["q"] == 1000 and r["ops"][0]["p"] == 1234.5


@need
def test_importing_the_same_file_twice_adds_nothing():
    with supa() as S, Chrome() as a:
        opened(S, a)
        add(a, "AAPL")
        a.js("st.pft='ops';switchTab('pf');true")
        csv = "date;type;titre;quantité;prix;frais\\n14/03/2025;achat;MC.PA;10;612,40;4,90\\n14/03/2025;achat;MC.PA;10;612,40;4,90"
        for _ in range(2):  # deux achats identiques dans un même fichier : gardés ; le même fichier une 2e fois : rien
            a.js(f"pfImport(new File(['{csv}'],'x.csv'));true")
            time.sleep(.6)
            assert sids(a) == ["AAPL", "MC.PA", "MC.PA"]
        assert "déjà" in a.js("document.querySelector('#pfbody').textContent")


def test_portfolio_order_is_the_same_on_every_device():
    ops = "{ops:[{id:'%s',t:'B',sid:'X',q:1,p:1,d:'2026-01-05',m:5}],u:5}"
    r = run(JS, f"[pfMerge(pfNorm({ops % 'a'}),pfNorm({ops % 'b'})),pfMerge(pfNorm({ops % 'b'}),pfNorm({ops % 'a'}))].map(x=>x.ops.map(o=>o.id).join())")
    assert r[0] == r[1]


# ------------------------------------------------------------------ calendriers des Bourses
CLOSED = {  # jours de semaine sans cotation relevés le 25/12/2026 sur trois titres par place (2025 entier et 2026)
    "SAP.DE": "2025-01-01 2025-04-18 2025-04-21 2025-05-01 2025-12-24 2025-12-25 2025-12-26 2025-12-31 2026-01-01 2026-04-03 2026-04-06 2026-05-01 2026-12-24",
    "MC.PA": "2025-01-01 2025-04-18 2025-04-21 2025-05-01 2025-12-25 2025-12-26 2026-01-01 2026-04-03 2026-04-06 2026-05-01",
    "ITX.MC": "2025-01-01 2025-04-18 2025-04-21 2025-05-01 2025-12-25 2025-12-26 2026-01-01 2026-04-03 2026-04-06 2026-05-01",
    "NESN.SW": "2025-01-01 2025-01-02 2025-04-18 2025-04-21 2025-05-01 2025-05-29 2025-06-09 2025-08-01 2025-12-24 2025-12-25 2025-12-26 2025-12-31 2026-01-01 2026-01-02 2026-04-03 2026-04-06 2026-05-01 2026-05-14 2026-05-25 2026-12-24",
    "ENEL.MI": "2025-01-01 2025-04-18 2025-04-21 2025-05-01 2025-08-15 2025-12-24 2025-12-25 2025-12-26 2025-12-31 2026-01-01 2026-04-03 2026-04-06 2026-05-01 2026-12-24",
    "SHEL.L": "2025-01-01 2025-04-18 2025-04-21 2025-05-05 2025-05-26 2025-08-25 2025-12-25 2025-12-26 2026-01-01 2026-04-03 2026-04-06 2026-05-04 2026-05-25 2026-08-31",
    "VOLV-B.ST": "2025-01-01 2025-01-06 2025-04-18 2025-04-21 2025-05-01 2025-05-29 2025-06-06 2025-06-20 2025-12-24 2025-12-25 2025-12-26 2025-12-31 2026-01-01 2026-01-06 2026-04-03 2026-04-06 2026-05-01 2026-05-14 2026-06-19 2026-12-24",
    "NOKIA.HE": "2025-01-01 2025-01-06 2025-04-18 2025-04-21 2025-05-01 2025-05-29 2025-06-20 2025-12-24 2025-12-25 2025-12-26 2025-12-31 2026-01-01 2026-01-06 2026-04-03 2026-04-06 2026-05-01 2026-05-14 2026-06-19 2026-12-24",
    "DSV.CO": "2025-01-01 2025-04-17 2025-04-18 2025-04-21 2025-05-29 2025-05-30 2025-06-05 2025-06-09 2025-12-24 2025-12-25 2025-12-26 2025-12-31 2026-01-01 2026-04-02 2026-04-03 2026-04-06 2026-05-14 2026-05-15 2026-05-25 2026-06-05 2026-12-24",
    "EQNR.OL": "2025-01-01 2025-04-17 2025-04-18 2025-04-21 2025-05-01 2025-05-29 2025-06-09 2025-12-24 2025-12-25 2025-12-26 2025-12-31 2026-01-01 2026-04-02 2026-04-03 2026-04-06 2026-05-01 2026-05-14 2026-05-25 2026-12-24",
    "PKN.WA": "2025-01-01 2025-01-06 2025-04-18 2025-04-21 2025-05-01 2025-06-19 2025-08-15 2025-11-11 2025-12-24 2025-12-25 2025-12-26 2025-12-31 2026-01-01 2026-01-06 2026-04-03 2026-04-06 2026-05-01 2026-06-04 2026-11-11 2026-12-24",
    "OMV.VI": "2025-01-01 2025-04-18 2025-04-21 2025-05-01 2025-12-24 2025-12-25 2025-12-26 2025-12-31 2026-01-01 2026-04-03 2026-04-06 2026-05-01 2026-10-26 2026-12-24",
}


@pytest.mark.parametrize("sym", sorted(CLOSED))
def test_exchange_calendars_match_reality(sym):
    d, got = dt.date(2025, 1, 1), []
    while d <= dt.date(2026, 12, 24):
        if d.weekday() < 5 and not FR.is_open(sym, d):
            got.append(d.isoformat())
        d += dt.timedelta(1)
    assert got == CLOSED[sym].split()


def test_no_false_alarm_when_some_exchanges_are_closed():
    def rep(now, last):
        rows = [{"id": s, "ix": ["STOXX600"], "last_date": d} for s, d in last.items()]
        return FR.report(rows, {"STOXX600": {"last_date": max(last.values())}}, now)["STOXX600"]
    eve = {"MC.PA": "2026-12-24", "SHEL.L": "2026-12-24", "SAP.DE": "2026-12-23", "NESN.SW": "2026-12-23", "ENEL.MI": "2026-12-23"}
    r = rep(dt.datetime(2026, 12, 24, 22, tzinfo=dt.timezone.utc), eve)
    assert r["n_late"] == 0 and not r["alert"]
    # lundi 28 : Londres fermée, Francfort ouverte ; un vrai retard reste signalé
    r = rep(dt.datetime(2026, 12, 28, 22, tzinfo=dt.timezone.utc), {"MC.PA": "2026-12-28", "SHEL.L": "2026-12-24", "SAP.DE": "2026-12-23"})
    assert r["late"] == ["SAP.DE"] and r["alert"]
