"""Lot 8 : bilan. Liste figée, versions figées, méthodologie, textes piégés dans les données, corrections du lot 7. Aucun accès réseau."""
import site_build as SB
import json
import os
import re
import shutil
import time

import pytest

from chrome import Chrome, served

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rd = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
TPL, FN = SB.template(), rd("supabase/functions/alertes/index.ts")
READY = "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('#tab-home .icard')"
need_web = pytest.mark.skipif(not os.path.exists(os.path.join(ROOT, "web", "index.html")), reason="page non construite")


def test_stoxx_list_is_frozen():
    import update_data as U
    L = U.get_stoxx600()  # lit le fichier du dépôt, sans requête
    assert len(L) == 600 == len({m["id"] for m in L}) == len({m["isin"] for m in L})
    assert all(re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}\d", m["isin"]) and m["name"] and m["country"] and m["index"] == "STOXX600" for m in L)
    assert "dws.com" not in rd("update_data.py") and re.fullmatch(r"20\d\d-\d\d-\d\d", json.loads(rd("stoxx600.json"))["date"])


def test_packages_and_actions_are_pinned():
    req = rd("requirements-ci.txt")
    pins = re.findall(r"^([\w-]+)==[\w.]+ \\$", req, re.M)
    lines = [x for x in req.splitlines() if x and not x.startswith("#")]
    assert len(pins) == sum(not x.startswith("    --hash=sha256:") for x in lines) >= 20
    direct = {x.strip().lower() for x in rd("requirements.txt").splitlines() if x.strip()}
    assert direct <= {p.lower().replace("_", "-") for p in pins}
    wf = rd(".github/workflows/update.yml")
    assert "--require-hashes -r requirements-ci.txt" in wf
    uses = re.findall(r"uses: (\S+)", wf)
    assert uses and all(re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", u) for u in uses)


def test_alert_function_survives_a_missing_column():
    assert "q(',lang,saved').catch(()=>q(',lang')).catch(()=>q(''))" in FN and "add column if not exists lang text" in rd("supabase/alertes.sql")
    test = FN[FN.index("subs.length)return out({error:'abonnement'}"):]
    assert test.index("IO.profiles([id])") < test.index("IO.claim(id")  # une erreur de base ne consomme pas un envoi


def test_one_failing_person_does_not_block_the_others():
    with served(ROOT) as b, Chrome(400, 300) as ch:
        ch.goto(b + "/sw.js", "true")
        ch.js("window.Deno={env:{get:()=>''},serve(){}};true")
        ch.js(FN + "\n;true")
        r = ch.js("""runBatch({subs:async()=>({rows:['a','b'].map(u=>({id:u,user_id:u,endpoint:'https://fcm.googleapis.com/'+u,created_at:'1970-01-01T00:00:01Z'})),next:null}),
          profiles:async()=>['a','b'].map(u=>({user_id:u,watchlist:[{id:'X',d:'2026-01-01'}],alerts:{},lang:null})),sent:async()=>({keys:[],count:{}}),
          claim:async u=>{if(u==='a')throw new Error('x');return 1;},push:async()=>201,drop:async()=>{}},[['res','X','2026-12-18',null,99,'X']],'',Date.parse('2026-12-18T12:00:00Z'))""")
        assert r["sent"] == 1 and r["errors"] == 1


@need_web
def test_methodology_covers_every_feature():
    with served(ROOT) as b, Chrome(1280, 900) as ch:
        ch.goto(b + "/web/index.html", READY)
        ch.js("navTo('method');true")
        txt = ch.js("$('#method').textContent")
        for w in ("France : plus de 1 Md€", "Dividende net", "Concurrents directs", "Simulateur", "Notes et alertes", "Vos données", "13F",
                  "Taux de chevauchement", "Tendance des cours", "Nombre effectif de positions", "liste arrêtée au"):
            assert w in txt, w
        assert "Xtrackers" not in txt
        assert ch.js("[...document.querySelectorAll('#method p')].filter(p=>/^Lecture\\s*:\\s*$/.test(p.textContent.trim())).length") == 0
        assert "PEA : actions" in txt


@need_web
def test_shared_device_drops_the_previous_subscription():
    with served(ROOT) as b, Chrome(1000, 800) as ch:
        ch.goto(b + "/web/index.html", READY)
        ch.js("""window.UNS=0;pushSub=async()=>({unsubscribe:async()=>{UNS++;}});store.set('push_uid','ancien');ACCT.s={user:{id:'nouveau'}};true""")
        ch.js("pushGuard().then(()=>true)")
        assert ch.js("UNS") == 1 and not ch.js("store.get('push_uid')")
        ch.js("store.set('push_uid','nouveau');true")
        ch.js("pushGuard().then(()=>true)")
        assert ch.js("UNS") == 1 and ch.js("store.get('push_uid')") == "nouveau"


@need_web
def test_mobile_buttons_are_large_and_do_not_overlap():
    with served(ROOT) as b, Chrome(390, 844) as ch:
        ch.goto(b + "/web/index.html", READY)
        ch.js("openDetail('AAPL');true")
        ch.wait("window._dc&&_dc.id==='AAPL'&&document.querySelectorAll('#drawer .dtabs button').length>5&&document.querySelector('#chRange button')")
        for sel in ("#drawer .dtabs button", "#chRange button"):
            r = ch.js("[...document.querySelectorAll('%s')].map(e=>{const r=e.getBoundingClientRect();return [r.width,r.height,e.scrollWidth-e.clientWidth]})" % sel)
            assert r and all(w >= 44 and h >= 44 and over <= 1 for w, h, over in r), (sel, r)
        # la croix ne recouvre pas le texte de l'en-tête
        assert ch.js("""(()=>{const c=document.querySelector('#drawer .close').getBoundingClientRect(),w=document.createTreeWalker(document.querySelector('#drawer .close').parentElement,4);
          while(w.nextNode()){const n=w.currentNode;if(!n.data.trim()||n.parentElement.closest('.close'))continue;const g=document.createRange();g.selectNodeContents(n);
            const m=n.parentElement.closest('.dmeta'),R=m?m.getBoundingClientRect().right:1e9; // ligne qui défile : le texte coupé n'est pas affiché
            for(const r of g.getClientRects())if(Math.min(r.right,R)>c.left&&r.left<c.right&&r.bottom>c.top&&r.top<c.bottom)return n.data;}return '';})()""") == ""
        assert ch.js("document.documentElement.scrollWidth<=innerWidth")


def _trap(o, key=None, skip=("sector", "trend", "country", "quality", "indices", "weights", "generated", "kpi", "sk_group")):
    if isinstance(o, dict):
        return {k: v if k in skip else _trap(v, k) for k, v in o.items()}
    if isinstance(o, list):
        return [_trap(x, key) for x in o]
    if isinstance(o, str) and " " in o and not re.match(r"\d{4}-\d\d", o):
        return o + "\"'><zz-x onmouseover=1>"
    return o


@need_web
def test_external_text_never_becomes_html(tmp_path):
    """Chaque texte des données reçoit une balise piégée : aucune ne doit apparaître dans la page."""
    d = tmp_path / "w"
    ids = ("AAPL", "MC.PA", "CSPX.L")
    shutil.copytree(os.path.join(ROOT, "web"), d, ignore=lambda p, n: [x for x in n if os.path.basename(p) in ("charts", "etf") and not x.startswith(ids)])
    for p in (d / "data").rglob("*.json"):
        if "i18n" not in p.parts:
            p.write_text(json.dumps(_trap(json.loads(p.read_text()))))
    bad = []
    with served(str(d)) as b, Chrome(1280, 900) as ch:
        ch.goto(b + "/index.html", READY)

        def check(tag, wait=.12):
            time.sleep(wait)
            if ch.js("document.querySelectorAll('zz-x,[onmouseover]').length"):
                bad.append(tag)
        check("accueil")
        ch.js("['AAPL','MC.PA','CSPX.L'].forEach(toggleWL);true")
        for t in ("news", "wn", "watch", "cal", "divs", "funds", "etf", "method", "al", "SP500/map", "SP500/sectors", "STOXX600/list:all", "FR1B/list:all"):
            ch.js(f"navTo('{t}');true")
            check(t)
        for i in ids:
            ch.js(f"openDetail('{i}');true")
            ch.wait(f"window._dc&&_dc.id==='{i}'&&document.querySelector('#dbody').children.length")
            for tb in ch.js("[...document.querySelectorAll('#drawer [data-dtab]')].map(x=>x.dataset.dtab)"):
                ch.js(f"st.dtab='{tb}';renderDTab(window._dc);true")
                check(i + " " + tb)
    assert bad == []
