"""Lot 7 : carnet de notes, alertes et notifications. Aucun accès réseau, aucune vraie clé."""
import site_build as SB
import base64
import json
import os
import re
import time
from datetime import datetime, timezone

import pytest

import alerts as A
import encrypt_page as EP
import vapid_keys as VK
from chrome import Chrome, served
from jsengine import block, run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rd = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
TPL, FN, SQL = SB.template(), rd("supabase/functions/alertes/index.ts"), rd("supabase/alertes.sql")
part = lambda s, n: s[s.index(f"/*{n}>*/"):s.index(f"/*<{n}*/")]
JS = part(FN, "AL")
NOW = datetime(2026, 12, 18, 22, 0, tzinfo=timezone.utc)
TRAP = "<img src=x onerror=alert(1)>"
READY = "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('#tab-home .icard')"
need_web = pytest.mark.skipif(not os.path.exists(os.path.join(ROOT, "web", "index.html")), reason="page non construite")
unb = lambda s: base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


# ---------------------------------------------------------------- faits
def co(i="AAA", **k):
    return {"id": i, "index": "SP500", "last_date": "2026-12-18", **k}


def test_facts_each_rule():
    F = lambda **k: [f for f in A.facts([co(**k)], [], NOW)]
    assert F(chg_1d=-.052) == [["mv", "AAA", "2026-12-18", -.052]]
    assert F(chg_1d=.019) == [] and F(chg_1d=.75) == []  # trop petit, ou cours douteux
    assert F(chg_1d=.1, last_date="2026-12-01") == []     # cours ancien
    assert F(rl=["2026-12-17", "av"]) == [["res", "AAA", "2026-12-17", None]]
    assert F(rl=["2026-12-02", "av"]) == []
    assert F(next_earnings="2026-12-18") == []            # S&P 500 : la publication réelle est connue
    assert F(next_earnings="2026-12-18", index="STOXX600") == [["exp", "AAA", "2026-12-18", 1]]
    assert F(ex_div="2026-12-22") == [["div", "AAA", "2026-12-18", "2026-12-22"]]  # mardi : deux séances avant = vendredi
    assert F(ex_div="2026-12-23") == []                   # trop tôt
    assert F(ex_div="2026-12-18") == []                   # déjà détaché


def test_monday_ex_date_counts_trading_days():
    from datetime import date
    assert A.sessions_before(date(2026, 12, 21), 2, "US") == date(2026, 12, 17)


def test_insider_purchases_grouped_by_day():
    r = lambda **k: {"k": "P", "d": "2026-12-16", "m": 8000, "dir": 1, **k}
    F = lambda rows: A.facts([co(ins={"rows": rows})], [], NOW)
    assert F([r()]) == []
    assert F([r(), r(m=9000, dir=0, off="CEO")]) == [["ins", "AAA", "2026-12-16", [2, 17000]]]
    assert F([r(k="S", m=1e6), r(m=1e6, dir=0, off=None, ten=1), r(m=1e6, d="2026-11-01")]) == []


def test_moving_average_crossing():
    ch = {"d0": "2026-12-14", "dt": [0, 1, 2, 3, 4], "c": [9, 9, 10, 11, 12], "s200": [10, 10, 10, 10, 10]}
    assert A.crossings(ch, "2026-12-18") == [("2026-12-17", 1)]  # égalité le 16 : passage compté le 17
    assert A.crossings({**ch, "c": [11, 11, 9, 9, 9]}, "2026-12-18") == [("2026-12-16", -1)]
    assert A.crossings({**ch, "s200": [None] * 5}, "2026-12-18") == [] and A.crossings(None, "2026-12-18") == []


def test_merge_keeps_first_seen_and_drops_old():
    old = [["mv", "A", "2026-12-18", .03, 100], ["mv", "A", "2026-11-18", .03, 50]]
    m = A.merge(old, [["mv", "A", "2026-12-18", .031], ["res", "B", "2026-12-18", None]], NOW)
    assert ["mv", "A", "2026-12-18", .031, 100] in m and len(m) == 2


# ---------------------------------------------------------------- transmission par GitHub
def test_send_skipped_without_secrets(capsys):
    assert A.send({}) is None and A.send({"SUPABASE_URL": "https://abc.supabase.co"}) is None
    assert A.send({"SUPABASE_URL": "https://evil.example", "ALERT_SECRET": "x"}, post=lambda *a: 1 / 0) is None


def test_send_pages_and_never_logs_secrets(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(A, "OUT", str(tmp_path / "a.json"))
    t = int(NOW.timestamp())
    json.dump({"f": [["mv", "MC.PA", "2026-12-18", .05, t], ["mv", "X", "2026-12-10", .05, t - 9 * 86400]]}, open(A.OUT, "w"))
    calls = []

    def post(u, body, h):
        calls.append((u, json.loads(body), h))
        return 200, json.dumps({"users": 20, "sent": 3, "next": "u1" if len(calls) == 1 else None, "secret": "corps"})
    assert A.send({"SUPABASE_URL": "https://abc.supabase.co/rest/v1/", "ALERT_SECRET": "s3cret"}, post, t) == 6
    assert [c[1]["after"] for c in calls] == ["", "u1"] and calls[0][0] == "https://abc.supabase.co/functions/v1/alertes"
    assert [f[1] for f in calls[0][1]["facts"]] == ["MC.PA"] and len(calls[0][1]["facts"][0]) == 6
    assert A.send({"SUPABASE_URL": "https://abc.supabase.co", "ALERT_SECRET": "s3cret"}, lambda *a: (500, "corps s3cret"), t) == 0
    out = capsys.readouterr().out
    assert "s3cret" not in out and "corps" not in out and "500" in out


# ---------------------------------------------------------------- règles, communes à la page et à la fonction
def test_same_rules_in_page_and_function():
    assert part(TPL, "AL") == part(FN, "AL")


def test_settings_are_cleaned():
    r = run(JS, "[alNorm(null),alNorm('x{'),alNorm({q:[25,3],tz:'<b>',def:{mv:4,res:0,zz:1},by:{A:{mv:3},B:{mv:'5'},['x'.repeat(50)]:{mv:3}},priv:1,wl:0,u:5})]")
    assert r[0] == r[1] and r[0]["q"] == [22, 8] and r[0]["def"]["mv"] == 5
    assert r[2]["q"] == [22, 8] and r[2]["tz"] == "Europe/Paris" and r[2]["def"]["mv"] == 5 and r[2]["def"]["res"] == 0
    assert r[2]["by"] == {"A": {"mv": 3}} and r[2]["priv"] == 1 and r[2]["wl"] == 0


def test_pick_follows_rules_sources_and_dates():
    js = JS + """const F=[['mv','A','2026-12-18',-.052,100],['mv','B','2026-12-18',.03,100],['res','P','2026-12-18',null,100],['ma','S','2026-12-18',1,100],['mv','A','2026-11-01',.2,100],['res','Z','2026-12-18',null,100]];
      const W=[{id:'A',d:'2026-12-01'},{id:'B',d:'2026-12-01'}],O=[{sid:'P',t:'B',q:2},{sid:'S',t:'B',q:2},{sid:'S',t:'S',q:2}];
      const go=(c,s)=>{const g=alNorm(c);return alPick(g,alIds(g,W,O),F,s).map(f=>f[0]+f[1]);};"""
    assert run(js, "go({},0)") == ["resP", "mvA"]  # B sous 5 %, S soldé, Z non suivi, A de novembre avant l'ajout
    assert run(js, "go({by:{B:{mv:3},A:{mv:0}}},0)") == ["resP", "mvB"]
    assert run(js, "go({pf:0},0)") == ["mvA"] and run(js, "go({wl:0},0)") == ["resP"] and run(js, "go({},101)") == []


def test_daily_cap_and_grouping():
    js = JS + "const L=n=>Array.from({length:n},(_,i)=>i),P=(n,u)=>alPlan(L(n),u).map(g=>g.length);"
    assert run(js, "[P(3,0),P(5,0),P(8,0),P(8,4),P(8,5),P(0,0),P(1,4)]") == [[1, 1, 1], [1] * 5, [1, 1, 1, 1, 4], [8], [], [], [1]]


def test_quiet_hours():
    assert run(JS, "[21,22,3,7,8].map(h=>alQuiet([22,8],h))") == [False, True, True, True, False]
    assert run(JS, "[[12,14,13],[12,14,14],[5,5,5]].map(x=>alQuiet([x[0],x[1]],x[2]))") == [True, False, False]


# ---------------------------------------------------------------- fonction Supabase, exécutée dans Chrome avec une base simulée
@pytest.fixture(scope="module")
def fn():
    with served(ROOT) as b, Chrome(400, 300) as ch:
        ch.goto(b + "/sw.js", "true")
        ch.js("""window.ENV={SUPABASE_URL:'https://x.supabase.co',SUPABASE_SERVICE_ROLE_KEY:'svc',ALERT_SECRET:'test-secret-test-secret'};
          window.Deno={env:{get:k=>ENV[k]},serve:f=>{window.H=f;}};true""")
        ch.js(FN + "\n;true")
        yield ch


def test_encryption_readable_by_the_browser_only(fn):
    from cryptography.hazmat.primitives import hashes, hmac
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    k, auth = ec.generate_private_key(ec.SECP256R1()), os.urandom(16)
    pub = k.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    msg = "AIR : −5,2 % aujourd'hui"
    m = unb(fn.js(f"encrypt({json.dumps(msg)},'{VK.b64(pub)}','{VK.b64(auth)}').then(b64u)"))

    def h(key, data):
        x = hmac.HMAC(key, hashes.SHA256())
        x.update(data)
        return x.finalize()
    salt, spub = m[:16], m[21:86]
    assert m[16:21] == b"\0\0\x10\0\x41"
    sh = k.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), spub))
    prk = h(salt, h(h(auth, sh), b"WebPush: info\0" + pub + spub + b"\1"))
    plain = AESGCM(h(prk, b"Content-Encoding: aes128gcm\0\1")[:16]).decrypt(h(prk, b"Content-Encoding: nonce\0\1")[:12], m[86:], None)
    assert plain == msg.encode() + b"\2"


def test_vapid_signature_with_generated_keys(fn):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
    pub, priv = VK.make()
    assert re.fullmatch(r"B[A-Za-z0-9_-]{86}", pub) and len(priv) == 43
    v = fn.js(f"vapid('https://web.push.apple.com/abc','{pub}','{priv}',1e12)")
    t, k = re.fullmatch(r"vapid t=(\S+), k=(\S+)", v).groups()
    h, p, s = t.split(".")
    assert k == pub and json.loads(unb(h))["alg"] == "ES256"
    c = json.loads(unb(p))
    assert c["aud"] == "https://web.push.apple.com" and c["exp"] == 10**9 + 43200 and "@" not in c["sub"]
    s = unb(s)
    ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), unb(pub)).verify(
        encode_dss_signature(int.from_bytes(s[:32], "big"), int.from_bytes(s[32:], "big")), f"{h}.{p}".encode(), ec.ECDSA(hashes.SHA256()))


def test_messages_are_facts_in_both_languages(fn):
    m = lambda f, l="fr", c="{}": fn.js(f"message({json.dumps(f)},alNorm({c}),'{l}','2026-12-18').b")
    d = "2026-12-18"
    assert m([["res", "NVDA", d, None, 1, "NVDA"]]) == "NVDA : résultats publiés"
    assert m([["mv", "AIR.PA", d, -.052, 1, "AIR"]]) == "AIR : −5,2 % aujourd'hui"
    assert m([["mv", "AIR.PA", "2026-12-17", -.052, 1, "AIR"]]) == "AIR : −5,2 % le 17 déc."
    assert m([["mv", "AIR.PA", d, -.052, 1, "AIR"]], "en") == "AIR: −5.2% today"
    assert m([["ins", "A", d, [2, 1.25e6], 1, "A"], ["ma", "B", d, 1, 1, "B"], ["ma", "C", d, 1, 1, "C"]]) == "A : achat d'un dirigeant, 1,3 M$ et 2 autres alertes"
    assert m([["exp", "MC.PA", d, 1, 1, "MC"]]) == "MC : résultats attendus aujourd'hui (date estimée)"
    assert m([["div", "T", d, "2026-12-22", 1, "T"]]) == "T : détachement du dividende le 22 déc."
    assert m([["res", "NVDA", d, None, 1, "NVDA"]], "fr", "{priv:1}") == "Nouvelle alerte sur un titre que vous suivez"
    for w in ("acheter", "vendre", "opportunité", "à saisir"):
        assert w not in part(FN, "PUSH").lower()


FAKE = """(()=>{const U='00000000-0000-0000-0000-00000000000';window.PUSHED=[];window.DROPPED=[];window.KEYS=[];window.CNT={};
  const facts=['A','B','C','D','E','F','G'].map(i=>['res',i,'2026-12-18',null,2000,i]);
  window.IOX={subs:async()=>({rows:[{id:'s1',user_id:U+1,endpoint:'https://fcm.googleapis.com/a',created_at:'1970-01-01T00:00:10Z'},{id:'s2',user_id:U+1,endpoint:'https://web.push.apple.com/b',created_at:'1970-01-01T00:00:10Z'},
      {id:'s3',user_id:U+2,endpoint:'https://evil.example/c',created_at:'1970-01-01T00:00:10Z'},{id:'s4',user_id:U+3,endpoint:'https://fcm.googleapis.com/d',created_at:'1970-01-01T01:00:00Z'}],next:null}),
    profiles:async()=>[1,2,3].map(n=>({user_id:U+n,watchlist:facts.map(f=>({id:f[1],d:'2026-01-01'})),alerts:{q:[22,8],tz:'Europe/Paris'},lang:'fr'})),
    sent:async()=>({keys:KEYS.map(k=>({user_id:k[0],key:k[1]})),count:{...CNT}}),
    claim:async(u,k)=>{if((CNT[u]||0)>=5||k.some(x=>KEYS.some(y=>y[0]===u&&y[1]===x)))return 0;CNT[u]=(CNT[u]||0)+1;k.forEach(x=>KEYS.push([u,x]));return CNT[u];},
    drop:async id=>{DROPPED.push(id);},push:async(s,t)=>{PUSHED.push([s.id,JSON.parse(t).b]);return s.id==='s2'?410:201;}};
  window.FACTS=facts;return true;})()"""


def test_batch_cap_duplicates_quiet_hours_and_dead_devices(fn):
    fn.js(FAKE)
    noon, night = "Date.parse('2026-12-18T12:00:00Z')", "Date.parse('2026-12-18T21:30:00Z')"
    assert fn.js(f"runBatch(IOX,FACTS,'',{night})")["sent"] == 0 and fn.js("PUSHED.length") == 0  # 22 h 30 à Paris
    r = fn.js(f"runBatch(IOX,FACTS,'',{noon})")
    p = [x for x in fn.js("PUSHED") if x[0] == "s1"]
    assert r["sent"] == 5 and len(p) == 5 and p[4][1].endswith("et 2 autres alertes")
    assert "s2" in fn.js("DROPPED") and not [x for x in fn.js("PUSHED") if x[0] in ("s3", "s4")]  # adresse refusée ; abonné après les faits
    fn.js("PUSHED.length=0;true")
    assert fn.js(f"runBatch(IOX,FACTS,'',{noon})")["sent"] == 0 and fn.js("PUSHED.length") == 0  # second passage : rien
    fn.js("CNT={};true")
    assert fn.js(f"runBatch(IOX,FACTS,'',{noon})")["sent"] == 0  # lendemain : jamais deux fois la même


def test_handler_access_control(fn):
    fn.js("""window.NET=[];window.fetch=async(u,o={})=>{NET.push([o.method||'GET',u,(o.headers||{}).Authorization||'']);
      if(u.includes('/auth/v1/user'))return (o.headers.Authorization==='Bearer bon')?new Response(JSON.stringify({id:'00000000-0000-0000-0000-000000000001'})):new Response('{}',{status:401});
      if(u.includes('push_claim'))return new Response(window.CL||'0');return new Response('[]');};
      window.CALL=async(h,b,m='POST')=>{const r=await H(new Request('https://x.supabase.co/functions/v1/alertes',{method:m,headers:h,...(m==='POST'?{body:b}:{})}));return [r.status,await r.text(),r.headers.get('access-control-allow-origin')];};true""")
    assert fn.js("CALL({'x-alert-secret':'faux'},'{}')")[0] == 401 and fn.js("NET.length") == 0  # refusé avant toute lecture
    fn.js("ENV.ALERT_SECRET='';true")
    assert fn.js("CALL({'x-alert-secret':''},'{}')")[0] == 401                                    # secret absent : fermé
    fn.js("ENV.ALERT_SECRET='test-secret-test-secret';true")
    ok = fn.js("CALL({'x-alert-secret':'test-secret-test-secret'},JSON.stringify({facts:[]}))")
    assert ok[0] == 200 and json.loads(ok[1]) == {"users": 0, "sent": 0, "next": None}
    assert fn.js("CALL({authorization:'Bearer faux'},'{\"test\":true}')")[0] == 401
    r = fn.js("CALL({authorization:'Bearer bon'},'{\"test\":true}')")
    assert r[0] == 404 and r[2] == "https://keozyz.github.io"                                      # aucun appareil abonné
    assert fn.js("CALL({},'','GET')")[0] == 405 and fn.js("CALL({},'','OPTIONS')")[0] == 204


# ---------------------------------------------------------------- base de données : contrôles de forme (exécution réelle : supabase/test_rls.sql)
def test_sql_isolation_and_cap():
    assert "alter table public.push_subs enable row level security" in SQL
    pol = re.findall(r"create policy .*", SQL)
    assert len(pol) == 3 and all("on public.push_subs" in p and "to authenticated" in p and "(select auth.uid()) = user_id" in p for p in pol)
    assert "revoke all on public.push_subs from anon, authenticated" in SQL
    assert "revoke all on public.push_sent, public.push_keys from anon, authenticated" in SQL
    assert "check (n between 1 and 5)" in SQL and "char_length(e ->> 'n') <= 500" in SQL
    for f in re.findall(r"function public\.(\w+)\([^)]*\) returns \w+\nlanguage plpgsql security definer", SQL):
        assert re.search(rf"revoke all on function public\.{f}\([^)]*\) from public, anon, authenticated", SQL), f
    assert re.search(r"grant execute on function public\.push_claim\(uuid, text\[\]\) to service_role;", SQL)
    host = lambda s: re.search(r"\(fcm.*?windows\\\.com\)", s).group(0)
    assert host(SQL) == host(FN)  # mêmes services autorisés
    rls = rd("supabase/test_rls.sql")
    assert "raise exception 'CONTROLES REUSSIS" in rls and "commit" not in rls.lower()


# ---------------------------------------------------------------- secrets
def test_only_the_public_key_reaches_the_page(capsys):
    base = {"SUPABASE_URL": "https://abcd1234.supabase.co", "SUPABASE_ANON_KEY": "sb_publishable_" + "x" * 30}
    pub, priv = VK.make()
    assert json.loads(EP.supa_config({**base, "VAPID_PUBLIC_KEY": pub}))["push"] == pub
    assert "push" not in json.loads(EP.supa_config({**base, "VAPID_PUBLIC_KEY": priv}))
    assert priv not in capsys.readouterr().out
    y = rd(".github/workflows/update.yml")
    assert "VAPID_PRIVATE" not in y and "VAPID_PRIVATE" not in TPL and "ALERT_SECRET" not in TPL


def test_key_tool_never_prints_secrets(monkeypatch, capsys):
    got = []
    monkeypatch.setattr(VK, "copy", got.append)
    monkeypatch.setattr("builtins.input", lambda *a: "")
    monkeypatch.setattr(VK.sys, "platform", "darwin")
    VK.main()
    out = capsys.readouterr().out
    assert len(got) == 3 and got[2] == "" and len(got[0]) == 43 and all(s not in out for s in got[:2])


# ---------------------------------------------------------------- réception
def test_service_worker():
    js = """var H={},shown=[],opened=[];var self={addEventListener:(k,f)=>{H[k]=f;},skipWaiting(){},clients:{claim(){},matchAll:()=>({then:f=>f([])}),openWindow:u=>{opened.push(u);}},
      registration:{scope:'https://s/',showNotification:(t,o)=>{shown.push([t,o.body,o.data.id]);}}};""" + rd("sw.js") + """
      const w={waitUntil(){}};H.push({...w,data:{json:()=>({t:'ScreenX',b:'NVDA : résultats publiés',id:'NVDA'})}});H.push({...w,data:{json(){throw 1;}}});
      for(const id of ['NVDA','javascript:alert(1)','//evil.example',''])H.notificationclick({...w,notification:{close(){},data:{id}}});"""
    r = run(js, "[shown,opened]")
    assert r[0][0] == ["ScreenX", "NVDA : résultats publiés", "NVDA"] and r[0][1][0] == "ScreenX"  # toujours affichée, même illisible
    assert r[1] == ["https://s/#f=NVDA"] + ["https://s/#t=al"] * 3
    assert "fetch" not in rd("sw.js") and "caches" not in rd("sw.js")


# ---------------------------------------------------------------- page
@pytest.fixture(scope="module")
def page():
    with served(ROOT) as b, Chrome(1280, 900) as ch:
        ch.goto(b + "/web/index.html", READY)
        ch.js("window.__e=[];addEventListener('error',e=>__e.push(e.message));window.alert=()=>{window.XSS=1;};true")
        yield ch
        assert ch.js("__e") == []


@need_web
def test_trapped_note_is_shown_as_text(page):
    page.js("WL.has('AAPL')||toggleWL('AAPL');noteOpen('AAPL');true")
    assert page.js("document.activeElement.id") == "noteTx"
    page.js(f"$('#noteTx').value={json.dumps(TRAP)};document.querySelector('[data-noteform]').requestSubmit();true")
    for go, sel in (("navTo('watch')", "#tbl .nt"), ("navTo('wn')", "#tab-wn .ncard p"), ("openDetail('AAPL')", "#fnote p")):
        page.js(go + ";true")
        time.sleep(.3)
        assert page.js(f"document.querySelector('{sel}').textContent") == TRAP, go
    page.js("noteOpen('AAPL');true")
    assert page.js("$('#noteTx').value") == TRAP and page.js("document.querySelectorAll('img[src=x]').length") == 0 and not page.js("window.XSS||0")
    page.js("document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));true")
    assert not page.js("$('#noteDlg').classList.contains('open')") and page.js("$('#drawer').classList.contains('open')")
    page.js("closeDetail();true")


@need_web
def test_note_length_storage_and_merge(page):
    page.js("NOTE_ID='AAPL';noteSave('é'.repeat(600));true")
    e = page.js("[...WL.values()].find(x=>x.id==='AAPL')")
    assert len(e["n"]) == 500 and re.match(r"\d{4}-\d\d-\d\dT.*Z$", e["nd"]) and e["np"] > 0
    o, n = "2026-12-01T10:00:00.000Z", "2026-12-02T10:00:00.000Z"
    m = lambda a, b: page.js(f"wlMerge({json.dumps(a)},{json.dumps(b)})")[0].get("n")
    old, new, bare, gone = {"id": "AAPL", "n": "a", "nd": o}, {"id": "AAPL", "n": "b", "nd": n}, {"id": "AAPL"}, {"id": "AAPL", "n": "", "nd": n}
    assert m([old], [new]) == m([new], [old]) == "b" and m([new], [bare]) == m([bare], [new]) == "b"
    assert m([old], [gone]) == m([gone], [old]) == ""


@need_web
def test_alert_centre_and_rules(page):
    page.js("""['AAPL','MSFT','CSPX.L'].forEach(i=>WL.has(i)||toggleWL(i));WL.forEach(e=>{e.d='2026-12-01';});AL.ids=null;AL.cfg=null;store.remove('alerts');
      AL.f=[['res','AAPL','2026-12-18',null,9e9],['mv','MSFT','2026-12-18',-.03,9e9],['mv','CSPX.L','2026-12-18',.06,9e9],['res','NVDA','2026-12-18',null,9e9]];navTo('al');true""")
    rows = "[...document.querySelectorAll('.alrow .wntk')].map(x=>x.textContent)"
    assert sorted(page.js(rows)) == ["AAPL", "CSPX"]
    page.js("(()=>{const s=document.querySelector('[data-alr=mv][data-alid=\"\"]');s.value='3';s.dispatchEvent(new Event('change',{bubbles:true}));})();true")
    assert sorted(page.js(rows)) == ["AAPL", "CSPX", "MSFT"] and page.js("JSON.parse(store.get('alerts')).def.mv") == 3
    page.js("(()=>{const s=$('#alAdd');s.value='AAPL';s.dispatchEvent(new Event('change',{bubbles:true}));document.querySelector('[data-alr=res][data-alid=AAPL]').click();})();true")
    assert sorted(page.js(rows)) == ["CSPX", "MSFT"]
    page.js("document.querySelector('[data-alreset=AAPL]').click();true")
    assert "AAPL" in page.js(rows)


@need_web
def test_permission_asked_only_after_a_click(tmp_path):
    pub, _ = VK.make()
    d = tmp_path / "w"
    d.mkdir()
    for n in ("icons", "fonts", "sw.js", "manifest.webmanifest", "data"):
        os.symlink(os.path.join(ROOT, "web", n), d / n)
    t = open(os.path.join(ROOT, "web", "index.html"), "rb").read()
    (d / "index.html").write_bytes(t.replace(EP.SUPA_MARK, json.dumps({"url": "https://test.supabase.co", "key": "k" * 40, "push": pub}).encode(), 1))
    with served(str(d)) as b, Chrome(1280, 900) as ch:
        ch.cmd("Page.enable")
        ch.cmd("Page.addScriptToEvaluateOnNewDocument", {"source": """window.ASK=0;window.CALLS=[];
          Object.defineProperty(Notification,'permission',{get:()=>window.PERM||'default'});Notification.requestPermission=async()=>{ASK++;return window.ANS||'granted';};
          window.SUB=null;const mk=()=>({endpoint:'https://fcm.googleapis.com/fcm/send/x',toJSON:()=>({keys:{p256dh:'p',auth:'a'}}),unsubscribe:async()=>{SUB=null;return true;}});
          const reg={pushManager:{getSubscription:async()=>SUB,subscribe:async o=>{window.OPT=o.userVisibleOnly;return SUB=mk();}}};
          Object.defineProperty(navigator,'serviceWorker',{value:{register:async u=>{window.REG=u;return reg;},ready:Promise.resolve(reg),getRegistration:async()=>reg,addEventListener(){}}});"""})
        ch.goto(b + "/index.html", READY)
        ch.js("""window.sbFetch=async(p,o={})=>{CALLS.push([o.method||'GET',p,o.body||'']);return [];};
          ACCT.s={access_token:'a',refresh_token:'b',expires_at:9e9,user:{id:'u1',email:'a@example.org'}};navTo('al');true""")
        ch.wait("document.querySelector('[data-push=on]')")
        time.sleep(1)
        assert ch.js("ASK") == 0 and not ch.js("window.REG||0")
        ch.js("ANS='denied';document.querySelector('[data-push=on]').click();true")
        ch.wait("document.querySelector('#alPush .aerr')")
        assert ch.js("ASK") == 1 and ch.js("SUB") is None and not ch.js("CALLS.some(c=>c[1].includes('push_subs'))")
        ch.js("ANS='granted';document.querySelector('[data-push=on]').click();true")
        ch.wait("document.querySelector('[data-push=off]')")
        post = [c for c in ch.js("CALLS") if "push_subs" in c[1]]
        assert post[0][0] == "POST" and json.loads(post[0][2])["user_id"] == "u1" and ch.js("OPT") is True and ch.js("REG") == "sw.js"
        ch.js("document.querySelector('[data-push=off]').click();true")  # désabonnement en un clic
        ch.wait("document.querySelector('[data-push=on]:not([disabled])')")
        assert ch.js("SUB") is None and [c for c in ch.js("CALLS") if c[0] == "DELETE" and "push_subs" in c[1]]
