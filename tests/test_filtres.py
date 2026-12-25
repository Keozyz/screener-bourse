"""Filtres chiffrés, filtres et vues enregistrés, seuils de cours : mêmes valeurs et mêmes règles dans la page et à l'envoi."""
import json
import os
import re
import time

import pytest

import filtres as F
from chrome import SLOW, Chrome, chrome_path, need_chrome, served
from fake_supa import supa
from jsengine import run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rd = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
part = lambda s, n: s.split(f"/*{n}>*/")[1].split(f"/*<{n}*/")[0]
FN = rd("supabase/functions/alertes/index.ts")
JS = part(FN, "AL")
READY = "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('#tab-home .icard')"
J = lambda x: json.dumps(x, ensure_ascii=False)


def co(px, day, i="AAA", **k):
    return dict({"id": i, "ticker": i, "last_px": px, "last_date": day, "ix": ["SP500"], "sector": "Technologie", "country": "États-Unis", "px_ccy": "USD"}, **k)


# ------------------------------------------------------------------ table des deux dernières séances
def test_table_keeps_the_previous_session():
    a = F.build([co(100, "2026-12-21", roic=.2, pe=20)], [], {"EUR": 1.07}, now=1000, save=False, prev={})
    r = a["r"]["AAA"]
    assert r[0] == "2026-12-21" and r[1] is None and r[4] == {}
    b = F.build([co(110, "2026-12-22", roic=.2, pe=None)], [], {"EUR": 1.07}, now=2000, save=False, prev=a)
    r, k = b["r"]["AAA"], b["k"]
    assert r[:3] == ["2026-12-22", "2026-12-21", 2000] and r[3][k.index("roic")] == 20 and r[4] == {"0": 100, str(k.index("pe")): 20}
    c = F.build([co(110, "2026-12-22", roic=.2, pe=None)], [], {}, now=3000, save=False, prev=b)  # reconstruite sans rien de neuf
    assert c["r"]["AAA"] == r
    d = F.build([co(110, "2026-12-22", roic=.1, pe=None)], [], {}, now=4000, save=False, prev=c)  # collecte complète, même séance
    assert d["r"]["AAA"][4] == {"0": 100, str(k.index("pe")): 20, str(k.index("roic")): 20} and d["r"]["AAA"][2] == 4000
    assert F.build([co(1, "2026-12-21")], [], {}, save=False, prev=d)["r"]["AAA"] == d["r"]["AAA"]  # jamais une séance plus ancienne


def test_missing_and_doubtful_values_are_null():
    v = lambda m, **k: F.value(k, m)
    assert v("pe", pe=float("nan")) is None and v("roic%", roic=None) is None and v("mcap", mcap=0) is None
    assert v("net_debt_ebitda", sector="Finance", net_debt_ebitda=3) is None and v("net_debt_ebitda", net_cash=5) == -1
    assert v("gc", sma_cross="death", sma_cross_days=3) is None and v("gc", sma_cross="golden", sma_cross_days=3) == 3


# ------------------------------------------------------------------ règles communes
def test_nd_never_passes_and_bounds_are_included():
    q = lambda c, v: run(JS, f"fltOk(fltNorm({J({'c': c})}),k=>({J(v)})[k])")
    assert q([["pe", 0, 25]], {"pe": 25}) and q([["pe", 0, 25]], {"pe": 0}) and not q([["pe", 0, 25]], {"pe": 25.1})
    assert not q([["pe", 0, 25]], {"pe": None}) and not q([["pe", None, 25]], {})
    assert q([["pe", None, 25], ["roic", 15, None]], {"pe": 9, "roic": 15}) and not q([["pe", None, 25], ["roic", 15, None]], {"pe": 9})


def test_saved_items_are_cleaned():
    bad = {"i": {"__proto__": {"k": "f"}, "abcdef": {"k": "f", "u": 5, "n": "A\u202eB" + "x" * 90, "q": {"c": [["pe", "1", 3], ["pe", 1, 2], ["<b>", 1, 2], ["roic", None, None]], "sec": 4}},
                 "abcdeg": {"k": "v", "u": 1, "n": "V", "c": ["pe", "pe", "<x>"]}, "abcdeh": {"k": "t", "u": 1, "id": "AAA", "o": "=", "p": 1, "d": "2026-01-01"},
                 "abcdei": {"k": "t", "u": 1, "id": "AAA", "o": ">", "p": 5, "d": "2026-01-01", "a": 7}, "abcdej": {"k": "f", "u": 2, "x": 1}}}
    r = run(JS, f"svNorm({J(J(bad))})")["i"]
    assert sorted(r) == ["abcdef", "abcdeg", "abcdei", "abcdej"] and len(r["abcdef"]["n"]) == 40 and "\u202e" not in r["abcdef"]["n"]
    assert r["abcdef"]["q"] == {"c": [["pe", None, 3]]} and r["abcdeg"]["c"] == ["pe"]
    for x in ("null", "[]", "3", '"x"', "{}"):
        assert run(JS, f"svNorm({x})") == {"v": 1, "i": {}}


def test_merge_keeps_every_item_and_the_latest_change():
    f = lambda n, u, **k: dict({"k": "f", "u": u, "n": n, "q": {"c": [["pe", 0, 9]]}, "a": 0}, **k)
    m = run(JS, "(()=>{const a=svNorm(%s),b=svNorm(%s);return [svMerge(a,b),svMerge(b,a)]})()" % (
        J({"i": {"aaaaaa": f("un", 1), "bbbbbb": f("ancien", 1), "cccccc": f("effacé", 5)}}),
        J({"i": {"bbbbbb": f("récent", 2), "cccccc": {"k": "f", "u": 9, "x": 1}, "dddddd": f("quatre", 1)}})))
    assert m[0] == m[1] and [m[0]["i"][k].get("n") for k in sorted(m[0]["i"])] == ["un", "récent", None, "quatre"]


def table(px, **k):
    t = {}
    for n, (day, p) in enumerate(px):
        t = F.build([co(p, day, **k)], [], {"EUR": 1.07}, now=1000 * (n + 1), save=False, prev=t)
    return t


TH = lambda o=">", p=105, d="2026-12-01", a=1: {"i": {"thresh": {"k": "t", "u": 1, "id": "AAA", "o": o, "p": p, "d": d, "a": a}}}
own = lambda sv, t, since=0: run(JS, f"alOwn({J(sv)},{J(t)},{since})")


def test_threshold_crossed_once_in_each_direction():
    D = [f"2026-12-{d}" for d in (14, 15, 16, 17, 18)]
    up = own(TH(), table([(D[0], 100), (D[1], 106)]))
    assert [x[:4] for x in up] == [["th", "AAA", D[1], [1, 105, "USD"]]]
    assert own(TH(), table([(D[0], 100), (D[1], 106), (D[2], 107)])) == []            # reste au-dessus : rien
    assert own(TH(), table([(D[0], 100), (D[1], 105)])) and own(TH(), table([(D[0], 105), (D[1], 106)])) == []
    assert own(TH(), table([(D[0], 106), (D[1], 100)])) == [] and own(TH("<"), table([(D[0], 106), (D[1], 100)]))[0][3][0] == -1
    assert own(TH(), table([(D[1], 106)])) == []                                      # aucune séance précédente connue
    assert own(TH(a=5_000_000), table([(D[0], 100), (D[1], 106)])) == []              # seuil créé après le franchissement
    assert own(TH(a=0), table([(D[0], 100), (D[1], 106)])) == [] and own(TH(), table([(D[0], 100), (D[1], 106)]), 9999) == []


def test_split_is_not_a_crossing():
    t = table([("2026-12-14", 200), ("2026-12-15", 51)], spl=[["2026-12-15", 4]])
    assert own(TH("<", 150), t) == []                       # 200 $ avant, 204 $ en équivalent après : pas passé sous 150 $
    assert own(TH(">", 202), t)[0][3][1] == 50.5            # seuil affiché dans la nouvelle unité


def test_filter_entry_and_exit():
    sv = {"i": {"filter": {"k": "f", "u": 1, "n": "Mon filtre", "a": 1, "q": {"ix": "SP500", "sec": "Technologie", "c": [["pe", None, 20]]}}}}
    t = F.build([co(1, "2026-12-14", pe=25), co(1, "2026-12-14", "BBB", pe=10), co(1, "2026-12-14", "CCC", pe=10), co(1, "2026-12-14", "DDD", pe=25, sector="Énergie")], [], {}, now=1, save=False, prev={})
    t = F.build([co(1, "2026-12-15", pe=15), co(1, "2026-12-15", "BBB", pe=None), co(1, "2026-12-15", "CCC", pe=11), co(1, "2026-12-15", "DDD", pe=15, sector="Énergie"),
                 co(1, "2026-12-15", "EEE", pe=5)], [], {}, now=2, save=False, prev=t)
    assert [x[:2] for x in own(sv, t)] == [["in", "AAA"], ["out", "BBB"]]
    sv["i"]["filter"]["a"] = 0
    assert own(sv, t) == []


def test_one_message_per_filter_and_daily_cap():
    f = [["th", "AAA", "2026-12-15", [1, 105, "USD"], 2, "AAA", "thresh"]] + [["in" if i % 2 else "out", f"C{i}", "2026-12-15", "Mon filtre", 2, f"C{i}", "filter"] for i in range(30)]
    p = run(JS, f"alPlan({J(f)},0).map(g=>g.length)")
    assert p == [1, 30]
    assert run(JS, f"alPlan({J(f)},4).map(g=>g.length)") == [31] and run(JS, f"alPlan({J(f)},5)") == []
    env = JS + part(FN, "PUSH").replace("async function", "async function")
    txt = lambda g, l, **c: run(env, f"message({J(g)},{J(c)},'{l}','2026-12-15')")
    m = txt(f[1:], "fr")
    assert m["b"] == "« Mon filtre » : 15 entrées (C1, C3, C5, C7…), 15 sorties (C0, C2, C4, C6…)" and m["id"] == ""
    assert txt(f[:1], "fr")["b"] == "AAA : cours passé au-dessus de 105 USD" and txt(f[:1], "en")["b"] == "AAA: price moved above 105 USD"
    assert txt(f[1:2], "en")["b"] == "“Mon filtre”: 1 out (C0)" and "Mon filtre" not in txt(f[1:], "fr", priv=1)["b"]


@need_chrome
def test_sending_once_per_crossing():
    t = table([("2026-12-14", 100), ("2026-12-15", 106)])
    env = JS + part(FN, "PUSH") + part(FN, "SEND")
    with Chrome() as ch:
        ch.goto("about:blank")
        ch.js(f"""(0,eval)({J(env.replace('const ', 'var '))});window.K=[];window.P=[];
          window.IOX={{subs:async()=>({{rows:[{{id:'s',user_id:'u',endpoint:'https://fcm.googleapis.com/x',created_at:'1970-01-01T00:00:01Z'}}],next:''}}),
          profiles:async()=>[{{user_id:'u',lang:'fr',alerts:{{q:[0,0]}},saved:{J(TH())}}}],sent:async()=>({{keys:K.map(key=>({{user_id:'u',key}})),count:{{}}}}),
          claim:async(u,k)=>{{if(k.some(x=>K.includes(x)))return 0;K.push(...k);return 1}},push:async(s,m)=>{{P.push(JSON.parse(m).b);return 201}},drop:async()=>{{}}}};true""")
        go = f"runBatch(IOX,[],'',Date.parse('2026-12-15T12:00:00Z'),{J(t)})"
        assert ch.js(go)["sent"] == 1 and ch.js(go)["sent"] == 0 and ch.js("P") == ["AAA : cours passé au-dessus de 105 USD"]
        assert ch.js("runBatch(IOX,[],'',Date.now(),null)")["sent"] == 0 and not ch.js("runBatch(IOX,[],'',Date.now())").get("errors")


def test_only_recent_sessions_are_sent(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "OUT", str(tmp_path / "t.json"))
    assert F.recent(10) is None
    F.build([co(1, "2026-12-14")], [], {}, now=1000)
    F.build([co(2, "2026-12-15")], [], {}, now=2000)
    assert F.recent(100, 2050)["r"].keys() == {"AAA"} and F.recent(100, 9000) is None


def test_column_script_is_safe():
    s = rd("supabase/filtres.sql").lower()
    assert "add column if not exists saved" in s and "< 200000" in s
    assert not re.search(r"\b(delete|truncate|update public|drop table|drop column|grant|disable)\b", re.sub(r"--.*", "", s))


# ------------------------------------------------------------------ page
@need_chrome
def test_page_and_sender_agree_on_real_values():
    """Mêmes métriques, mêmes valeurs, mêmes sociétés retenues."""
    t = json.load(open(os.path.join(ROOT, "data", "table.json"), encoding="utf-8"))
    with served(ROOT) as b, Chrome() as ch:
        ch.goto(b + "/web/index.html", READY)
        assert ch.js("FM.flatMap(x=>x[1])") == F.METRICS
        ch.js(f"window.T={J(t)};true")
        assert ch.js("""(()=>{const bad=[];ALL.forEach(c=>{const r=T.r[c.id];if(!r)return;T.k.forEach((k,i)=>{if(k==='px')return;const a=FV(c,k),b=r[3][i];
          if((a===null)!==(b===null)||a!==null&&Math.abs(a-b)>1e-4*Math.max(1,Math.abs(a)))bad.push([c.id,k,a,b]);});});return bad.slice(0,5)})()""") == []
        assert ch.js("""(()=>{const bad=[];PRESETS.forEach(p=>{const q={...p.q,ix:'SP500'},g=r=>k=>k[0]==='_'?r[7][{_ix:0,_sec:1,_cty:2,_pea:3,_moat:4,_ai:5,_th:6}[k]]:r[3][T.k.indexOf(k)];
          ALL.forEach(c=>{const r=T.r[c.id];if(r&&fltOk(q,g(r))!==(inIx(c,'SP500')&&p.f(c)))bad.push([p.k,c.id]);});});return bad.slice(0,5)})()""") == []


def typ(ch, sel, v):
    ch.js(f"(()=>{{const i=document.querySelector({J(sel)});i.focus();i.value={J(v)};i.dispatchEvent(new Event('input',{{bubbles:true}}));}})();true")
    time.sleep(.25)


def pick(ch, sel, v):
    ch.js(f"(()=>{{const i=document.querySelector({J(sel)});i.value={J(v)};i.dispatchEvent(new Event('change',{{bubbles:true}}));}})();true")


@need_chrome
def test_build_save_share_and_delete_a_filter():
    with served(ROOT) as b, Chrome(1440, 900) as ch:
        ch.goto(b + "/web/index.html", READY)
        ch.js("navTo('SP500/list:all');$('#critBtn').click();true")
        pick(ch, "#crit [data-cadd]", "roic")
        typ(ch, "#crit [data-ci='0'] [data-cb='1']", "15,5")
        pick(ch, "#crit [data-cadd]", "pe")
        typ(ch, "#crit [data-ci='1'] [data-cb='2']", "20")
        assert ch.js("document.activeElement.dataset.cb") == "2"                       # la saisie n'est jamais interrompue
        want = ch.js("ALL.filter(c=>inIx(c,'SP500')&&c.roic!=null&&c.roic>=.155&&c.pe!=null&&c.pe<=20).length")
        assert 0 < want < 503 and ch.js("window._rows.length") == want and ch.js("$('#critN').textContent").startswith(str(want))
        med = ch.js("[critMed('roic')[0],median(ALL.filter(c=>inIx(c,'SP500')).map(c=>c.roic))*100]")
        assert abs(med[0] - med[1]) < 1e-9 and "médiane" in ch.js("$('#crit').textContent") and "n.d. ne passe pas" in ch.js("$('#crit').textContent")
        typ(ch, "#crit [data-ci='1'] [data-cb='2']", "abc")
        assert ch.js("document.querySelector(\"#crit [data-ci='1'] [data-cb='2']\").classList.contains('bad')")
        typ(ch, "#crit [data-ci='1'] [data-cb='2']", "20")
        h = ch.js("location.hash")
        assert "cr=roic~15.5~,pe~~20" in h
        ch.js("document.querySelector('[data-cact=new]').click();$('#critAct input').value='<img src=x onerror=alert(1)>';$('#critAct form button').click();true")
        assert ch.js("document.querySelectorAll('img[src=x]').length") == 0 and "<img src=x" in ch.js("$('#snav').textContent")
        typ(ch, "#crit [data-ci='1'] [data-cb='2']", "18")
        assert ch.js("!!document.querySelector('[data-cact=upd]')") and ch.js("Object.values(SV.data.i)[0].q.c[1][2]") == 20  # rien d'écrasé sans le demander
        ch.js("document.querySelector('[data-cact=upd]').click();true")
        assert ch.js("Object.values(SV.data.i)[0].q.c[1][2]") == 18 and ch.js("!document.querySelector('[data-cact=upd]')")
        ch.goto(b + "/web/manifest.webmanifest")
        ch.goto(b + "/web/index.html" + h, READY)                                      # lien partagé
        assert ch.js("window._rows.length") == want and ch.js("st.crit") == [["roic", 15.5, None], ["pe", None, 20]]
        ch.js("navTo(document.querySelector('#snav a[data-nav*=\"flt:\"]').dataset.nav);true")
        assert ch.js("st.crit[1][2]") == 18
        ch.js("window.confirm=()=>true;document.querySelector('[data-cact=del]').click();true")
        assert ch.js("svAll('f').length") == 0 and ch.js("Object.values(SV.data.i)[0].x") == 1


@need_chrome
def test_hostile_links_are_ignored():
    with served(ROOT) as b, Chrome() as ch:
        for h in ("cr=<img src=x onerror=alert(1)>~1~2", "cr=__proto__~1~2,constructor~1~", "cr=pe~1e999~,pe~NaN~", "cr=" + "pe~1~2," * 200, "cr=pe~~"):
            ch.goto(b + "/web/manifest.webmanifest")
            ch.goto(b + "/web/index.html#t=list&" + h, READY)
            assert ch.js("st.crit.length") == 0 and ch.js("window._rows.length") > 100, h


@need_chrome
def test_presets_become_editable_models():
    with served(ROOT) as b, Chrome(1440, 900) as ch:
        ch.goto(b + "/web/index.html", READY)
        ch.js("navTo('SP500/preset:garp');true")
        n = ch.js("window._rows.length")
        assert "ROIC" in ch.js("$('#crit').textContent") and ch.js("window._rows.every(c=>c.roic>=.15&&c.pe<=25&&c.net_debt_ebitda<=2.5)")
        ch.js("document.querySelector('[data-ced]').click();true")
        typ(ch, "#crit [data-ci='0'] [data-cb='1']", "5")                               # critère assoupli : la sélection d'origine ne bouge pas
        assert ch.js("st.preset") == "" and ch.js("window._rows.length") > n and ch.js("PRESETS[0].q.c[0][1]") == 15
        assert ch.js("window._rows.length") == ch.js("ALL.filter(c=>inIx(c,'SP500')&&critOk([['roic',5,null],['pe',0,25],['net_debt_ebitda',null,2.5]],k=>FV(c,k))).length")
        ch.js("navTo('SP500/preset:wide');true")
        pick(ch, "#crit [data-cadd]", "pe")
        assert ch.js("st.moat") == "Large" and ch.js("window._rows.every(c=>c.moat&&c.moat.w==='Large')")


@need_chrome
def test_currency_of_market_cap_criterion():
    with served(ROOT) as b, Chrome() as ch:
        ch.goto(b + "/web/index.html#t=list&ix=STOXX600&cr=mcap~50~", READY)
        n = ch.js("window._rows.length")
        ch.js("st.ccy='EUR';true")
        assert ch.js("critParse('mcap~50~','EUR',DATA.fx.EUR)[0][1]") == pytest.approx(50 / ch.js("DATA.fx.EUR"), rel=.01)
        assert ch.js("critStr([['mcap',50,null]],'EUR')") == "mcapE~50~" and n > 10


@need_chrome
def test_own_columns():
    with served(ROOT) as b, Chrome(1440, 900) as ch:
        ch.goto(b + "/web/manifest.webmanifest")
        ch.js("localStorage.setItem('level','adv');true")
        ch.goto(b + "/web/index.html#t=list", READY)
        ch.js("$('#colBtn').click();true")
        assert ch.js("document.activeElement.name") == "n"
        ch.js("$('#colDlg [data-colr][data-i=\"0\"]').click();true")
        pick(ch, "#colDlg [data-coladd]", "beta")
        ch.js("(()=>{let b;for(let i=0;i<40&&(b=[...document.querySelectorAll('#colDlg [data-colm=\"-1\"]')].pop())&&CD.c[0]!=='beta';i++){const j=CD.c.indexOf('beta');$(`#colDlg [data-colm=\"-1\"][data-i=\"${j}\"]`).click();}})();true")
        ch.js("$('#colDlg input').value='Ma vue';$('#colDlg form .abtn').click();true")
        cols = ch.js("[...document.querySelectorAll('#tbl thead th[data-k]')].map(t=>t.dataset.k)")
        assert cols[:2] == ["ticker", "beta"] and "sector" not in cols and ch.js("$('#view').selectedOptions[0].textContent") == "Ma vue"
        ch.goto(b + "/web/manifest.webmanifest")
        ch.goto(b + "/web/index.html#t=list", READY)
        assert ch.js("[...$('#view').options].map(o=>o.textContent)")[0] == "Ma vue"
        ch.js("$('#view').value=[...$('#view').options][0].value;$('#view').onchange({target:$('#view')});$('#colBtn').click();window.confirm=()=>true;$('[data-coldel]').click();true")
        assert ch.js("st.view") == "essential" and ch.js("[...$('#view').options].map(o=>o.textContent)")[0] == "Essentielle"


@need_chrome
def test_threshold_from_a_stock_page():
    with served(ROOT) as b, Chrome(390, 844) as ch:
        ch.goto(b + "/web/index.html", READY)
        ch.js("openDetail('AAPL');true")
        ch.wait("document.querySelector('[data-thadd]')")
        ch.js("document.querySelector('[data-thadd]').click();true")
        ch.wait("st.tab==='al'")
        ch.js("$('[data-thform]').p.value='99';renderAl();true")                      # la page se recharge pendant la saisie
        assert ch.js("[document.activeElement.name,$('[data-thform]').p.value]") == ["p", "99"]
        ch.js("(()=>{const f=$('[data-thform]');f.p.value='1 234,5';f.querySelector('button').click();})();true")
        assert ch.js("svAll('t')[0][1]")["p"] == 1234.5 and "234,5" in ch.js("$('#alTh').textContent")
        ch.js("(()=>{const f=$('[data-thform]');f.t.value='AAPL';f.p.value='-3';f.querySelector('button').click();})();true")
        assert "Prix invalide" in ch.js("$('#alTh').textContent") and ch.js("svAll('t').length") == 1
        assert ch.js("Math.min(...[...document.querySelectorAll('#alTh button,#alTh input,#alTh select')].map(x=>x.getBoundingClientRect().height))") >= 44
        assert ch.js("document.documentElement.scrollWidth<=innerWidth+1")
        ch.js("document.querySelector('[data-thdel]').click();true")
        assert ch.js("svAll('t').length") == 0


@need_chrome
def test_list_stays_fast_with_criteria():
    with served(ROOT) as b, Chrome(1440, 900) as ch:
        ch.goto(b + "/web/index.html", READY)
        ch.js("navTo('SP500/list:all');st.crit=FM.flatMap(x=>x[1]).slice(0,12).map(m=>[m.replace('%',''),-1e9,null]);renderTable();true")
        ms = ch.js("(()=>{const L=[];for(let i=0;i<15;i++){tblDirty();const t=performance.now();renderTable();L.push(performance.now()-t);}return L.sort((a,b)=>a-b)[7]})()")
        assert ms < 50 * SLOW, ms


# ------------------------------------------------------------------ compte
FLT = "svPut('',{k:'f',n:%s,q:fltNorm({ix:'SP500',c:[['pe',0,20]]}),a:0});true"


def opened(S, ch, uid="u1"):
    ch.goto(S.base + "/manifest.webmanifest")
    if uid:
        ch.js("localStorage.setItem('screenx_session',%s)" % J(J(S.session(uid))))
    ch.goto(S.base + "/index.html", READY)
    if uid:
        ch.wait("ACCT.sync&&ACCT.sync!=='…'")


names = lambda ch: sorted(ch.js("svAll('f').map(x=>x[1].n)"))


@need_chrome
def test_two_devices_lose_nothing():
    with supa() as S, Chrome() as a, Chrome() as b:
        opened(S, a)
        opened(S, b)
        a.js(FLT % "'Un'")
        a.js("acctSync()")
        b.js(FLT % "'Deux'")
        b.js("acctSync()")
        a.js("acctSync()")
        assert names(a) == names(b) == ["Deux", "Un"] and len(S.rows["u1"]["saved"]["i"]) == 2
        a.js("svDel(svAll('f').find(x=>x[1].n==='Un')[0]);true")
        a.js("acctSync()")
        b.js("(()=>{const [id,x]=svAll('f').find(x=>x[1].n==='Deux');svPut(id,{...x,n:'Deux bis'});})();true")
        b.js("acctSync()")
        a.js("acctSync()")
        assert names(a) == names(b) == ["Deux bis"]


@need_chrome
def test_before_the_column_exists_filters_stay_on_the_device():
    with supa() as S, Chrome() as a:
        S.missing = {"saved"}
        opened(S, a)
        a.js(FLT % "'Un'")
        a.js("acctSync()")
        assert a.js("ACCT.noSv") is True and "seulement" in a.js("svHere()") and names(a) == ["Un"] and a.js("ACCT.err||''") == ""
        S.missing = set()
        opened(S, a)
        assert names(a) == ["Un"] and len(S.rows["u1"]["saved"]["i"]) == 1


@need_chrome
def test_filters_never_leak_to_another_account():
    with supa() as S, Chrome() as a:
        a.goto(S.base + "/manifest.webmanifest")
        a.goto(S.base + "/index.html", READY)
        a.js(FLT % "'Avant connexion'")
        a.js(f"acctSave({J(S.session('u1'))});acctIn()")
        assert names(a) == ["Avant connexion"] and len(S.rows["u1"]["saved"]["i"]) == 1     # créé sans compte : rejoint le compte
        a.js("acctAction('out')")
        a.wait("!ACCT.s")
        assert names(a) == [] and not [k for k in a.js("Object.keys(localStorage)") if k.startswith("screenx_sv_")]
        a.js(f"acctSave({J(S.session('u2'))});acctIn()")
        assert names(a) == [] and S.rows["u2"]["saved"]["i"] == {}


@need_chrome
def test_small_charts_arrive_after_the_list():
    with served(ROOT) as b, Chrome(1440, 900) as ch:
        ch.goto(b + "/web/index.html#t=list&ix=SP500", READY)
        ch.wait("!SPK.wait&&window._tbl")
        assert ch.js("document.querySelectorAll('#tbl tbody svg polyline').length") > 20 and ch.js("document.querySelectorAll('.spk0').length") == 0
        assert ch.js("ALL.filter(c=>c.spark&&c.spark.length>40).length") > 1000
        assert ch.js("(()=>{const c={id:'ZZ'};SPK.wait=true;const h=COL.spark.h(c);SPK.wait=false;return [/spk0/.test(h),COL.spark.h(c)===D]})()") == [True, True]
