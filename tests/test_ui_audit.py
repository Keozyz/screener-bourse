"""Audit du 17/12/2026, bloc U : vitesse de la liste et des curseurs (U1), mobile (U2), clavier (U3), accessibilité (U4).

Mesures dans Chrome headless sur le site local (web/, produit par update_data.py --html-only).
Ignorés si Chrome ou le site local manquent."""
import os
import re

import pytest

from chrome import Chrome, need_chrome, served, SLOW
from jsengine import TPL

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pytestmark = [need_chrome, pytest.mark.skipif(not os.path.exists(os.path.join(ROOT, "web/data/main.json")),
                                              reason="site local absent (update_data.py --html-only)")]
READY = "typeof ALL!=='undefined'&&ALL.length>1000&&typeof renderTable==='function'&&document.querySelector('#tbl')"

# Éléments touchables (zone de 44 × 44 px au moins sous 700 px de large)
TOUCH = 'a,button,select,input,textarea,[data-open],[tabindex]:not([tabindex="-1"]),.q,.qi'
AUDIT = r"""(()=>{const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'&&getComputedStyle(e).opacity!=='0';};
const nm=e=>(e.getAttribute('aria-label')||'').trim()||(/[\p{L}\p{N}]/u.test(e.textContent)?e.textContent.trim():'');
const btn=[...document.querySelectorAll('button,[role=button]')].filter(e=>!nm(e)).map(e=>e.outerHTML.slice(0,80));
const sel=[...document.querySelectorAll('select')].filter(s=>!s.getAttribute('aria-label')&&!(s.id&&document.querySelector(`label[for="${s.id}"]`))&&!s.closest('label')).map(s=>s.id);
const small=[];[...document.querySelectorAll('body *')].forEach(e=>{if(!vis(e)||e.closest('svg'))return;if(![...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()))return;
  const fs=parseFloat(getComputedStyle(e).fontSize);if(fs<MIN)small.push((e.className||e.tagName)+'@'+fs);});
return {btn,sel,small};})()"""


@pytest.fixture(scope="module")
def site():
    with served(ROOT) as base:
        yield base


def open_list(ch, base, idx="ALL"):
    ch.goto(base + "/web/index.html", READY)
    ch.js(f"localStorage.clear();st.idx='{idx}';navTo('list:all');renderTable();true")


# ---------- U1
def test_u1_curseur_attend_la_pause():
    assert "const W_DEBOUNCE = 120;" in TPL and "},W_DEBOUNCE);" in TPL


def test_u1_temps_liste_et_ponderations(site):
    with Chrome() as ch:
        open_list(ch, site)
        r = ch.js("""(()=>{const lay=()=>document.body.offsetHeight,T=f=>{const t=performance.now();f();lay();return performance.now()-t;};
          const med=a=>a.sort((x,y)=>x-y)[a.length>>1];
          const list=[];for(let i=0;i<7;i++){tblDirty();list.push(T(renderTable));}
          const w=[];for(let i=0;i<5;i++)w.push(T(()=>setWeights({...WCUR,growth:10+i},false)));
          return {list:med(list),weights:med(w),n:window._rows.length,dom:document.querySelectorAll('#tbl tbody tr[data-id]').length};})()""")
        print("U1", r)
        assert r["n"] == 1103 or r["n"] > 1000
        assert r["list"] < 250 * SLOW, r
        assert r["weights"] < 150 * SLOW, r
        assert r["dom"] == 100  # rendu progressif


def test_u1_defilement_charge_la_suite(site):
    with Chrome() as ch:
        open_list(ch, site)
        ch.js("document.querySelector('#tbl tbody tr.more').scrollIntoView();true")
        ch.wait("document.querySelectorAll('#tbl tbody tr[data-id]').length>=300", 10)
        ch.js("showAllRows();true")
        n = ch.js("[...document.querySelectorAll('#tbl tbody tr[data-id] td:first-child')].map(t=>+t.textContent)")
        assert n == list(range(1, len(n) + 1)) and len(n) == ch.js("window._rows.length")


def test_u1_formats_identiques():
    # les formateurs mis en cache rendent exactement ce que rendait toLocaleString
    from jsengine import run, block
    js = "const nul=v=>v==null||(typeof v==='number'&&!Number.isFinite(v));const D='n.d.';const NBSP='\\u00a0';" + block("NF")
    old = "const old=(v,d)=>{const r=Number(v).toLocaleString('fr-FR',{minimumFractionDigits:d,maximumFractionDigits:d,useGrouping:true});return /^-0([,]0+)?$/.test(r)?r.slice(1):r;};"
    vals = "[0,-0,-0.0004,1234567.891,-98765.4321,0.5,1e12,3.14159,-1.005]"
    assert run(js + old, f"{vals}.flatMap(v=>[0,1,2,3].map(d=>old(v,d)===fr(v,d))).every(Boolean)")


# ---------- U2
def test_u2_mobile(site):
    with Chrome(390, 844) as ch:
        ch.viewport(390, 844, mobile=True)
        open_list(ch, site)
        r = ch.js(f"""(()=>{{const els=[...document.querySelectorAll('#tab-list :is({TOUCH})')].filter(e=>{{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;}});
          const small=els.filter(e=>{{const r=e.getBoundingClientRect();return r.width<43.5||r.height<43.5;}}).map(e=>e.tagName+'.'+e.className);
          const heads=[...document.querySelectorAll('#tbl thead th')].filter(t=>t.getClientRects().length&&t.getBoundingClientRect().left<390).map(t=>t.dataset.k);
          return {{n:els.length,small:small.length,ex:small.slice(0,5),heads}};}})()""")
        print("U2", r)
        assert r["small"] == 0, r
        assert r["heads"][:3] == ["ticker", "last_px", "chg_1d"] and "sector" not in r["heads"][:3], r


def test_u2_pas_de_vide_a_gauche_du_symbole(site):
    with Chrome() as ch:
        open_list(ch, site)
        r = ch.js("""(()=>{const td=document.querySelector('#tbl tbody td.sticky'),tk=td.querySelector('.tk');
          const kids=[...td.children].filter(e=>e.compareDocumentPosition(tk)&Node.DOCUMENT_POSITION_FOLLOWING);
          return kids.map(e=>({c:e.className,o:+getComputedStyle(e).opacity,w:e.getBoundingClientRect().width}));})()""")
        # rien d'invisible ne réserve de place avant le symbole (pas d'emplacement de logo vide)
        assert all(k["o"] > 0 or k["w"] == 0 for k in r), r
        assert not any("logo" in k["c"] for k in r)


# ---------- U3
def test_u3_clavier_ouvre_et_ferme_la_fiche(site):
    with Chrome() as ch:
        open_list(ch, site, "SP500")
        ch.js("document.getElementById('q').value='AAPL';st.q='AAPL';renderTable();document.querySelector('#critBtn').focus();true")
        for _ in range(60):  # Tab jusqu'à la ligne AAPL
            ch.key("Tab")
            if ch.js("document.activeElement.matches('tr[data-id]')"):
                break
        assert ch.js("document.activeElement.dataset.id") == "AAPL"
        ch.key("Enter")
        ch.wait("document.getElementById('drawer').classList.contains('open')&&window._dc&&_dc.id==='AAPL'", 20)
        assert ch.js("document.getElementById('drawer').contains(document.activeElement)")
        for _ in range(80):  # le focus reste dans la fiche
            ch.key("Tab")
            assert ch.js("document.getElementById('drawer').contains(document.activeElement)")
        ch.key("Tab", shift=True)
        assert ch.js("document.getElementById('drawer').contains(document.activeElement)")
        ch.key("Escape")
        assert ch.js("!document.getElementById('drawer').classList.contains('open')")
        assert ch.js("document.activeElement.matches('tr[data-id]')&&document.activeElement.dataset.id") == "AAPL"


def test_u3_elements_data_open_focalisables(site):
    with Chrome() as ch:
        ch.goto(site + "/web/index.html", READY)
        ch.js("switchTab('home');true")
        r = ch.js("""(()=>{const a=[...document.querySelectorAll('[data-open]')];
          return {n:a.length,bad:a.filter(e=>!(e.tagName==='BUTTON'||e.hasAttribute('href')||e.tabIndex>=0)).length,
            id:(a.find(e=>e.classList.contains('mvr'))||{}).dataset?.open};})()""")
        assert r["n"] > 0 and r["bad"] == 0
        ch.js(f"document.querySelector('.mvr[data-open=\"{r['id']}\"]').focus();true")
        ch.key(" ")
        ch.wait(f"document.getElementById('drawer').classList.contains('open')&&_dc.id==={r['id']!r}", 20)
        ch.key("Escape")
        assert ch.js("document.activeElement.classList.contains('mvr')")


def test_u3_parametres_et_connexion_gardent_le_focus(site):
    with Chrome() as ch:
        ch.goto(site + "/web/index.html", READY)
        ch.js("document.getElementById('setBtn').click();true")
        ch.wait("document.getElementById('setp').contains(document.activeElement)", 5)
        for _ in range(40):
            ch.key("Tab")
            assert ch.js("document.getElementById('setp').contains(document.activeElement)")
        ch.key("Escape")
        assert ch.js("!document.getElementById('setp').classList.contains('open')&&document.activeElement.id==='setBtn'")
        ch.js("acctOpen();true")
        for _ in range(15):
            ch.key("Tab")
            assert ch.js("document.getElementById('acctDlg').contains(document.activeElement)")
        ch.key("Escape")
        assert ch.js("!document.getElementById('acctDlg').classList.contains('open')")


def test_u3_focus_visible():
    assert re.search(r":focus-visible\{outline:2px solid", TPL)
    assert "tr:focus-visible" in TPL


# ---------- U4
@pytest.mark.parametrize("w,mobile,minpx", [(1280, False, 11), (390, True, 12)])
def test_u4_noms_etiquettes_tailles(site, w, mobile, minpx):
    with Chrome(w, 900) as ch:
        ch.viewport(w, 900, mobile=mobile)
        ch.goto(site + "/web/index.html", READY)
        out = {}
        for name, setup in [("accueil", "switchTab('home')"), ("liste", "st.idx='SP500';navTo('list:all')"),
                            ("fiche", "openDetail('AAPL')"), ("parametres", "closeDetail();document.getElementById('setBtn').click()")]:
            ch.js(setup + ";true")
            if name == "fiche":
                ch.wait("document.querySelector('#dbody')&&document.querySelector('#dbody').children.length", 20)
            out[name] = ch.js(AUDIT.replace("MIN", str(minpx)))
        print("U4", {k: {kk: len(vv) for kk, vv in v.items()} for k, v in out.items()})
        for k, v in out.items():
            assert v["btn"] == [], (k, v["btn"][:5])
            assert v["sel"] == [], (k, v["sel"])
            assert v["small"] == [], (k, v["small"][:8])


def test_u4_contraste_texte_grise():
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]

    def ratio(a, b):
        x, y = sorted([lum(a), lum(b)], reverse=True)
        return (x + 0.05) / (y + 0.05)
    light = re.search(r"--text-3:(#[0-9a-f]{6})", TPL).group(1)
    dark = re.findall(r"--text-3:(#[0-9a-f]{6})", TPL)[1]
    for bg in ("#ffffff", "#f3f4f6", "#f4f5f7"):
        assert ratio(light, bg) >= 4.5, (light, bg)
    for bg in ("#12161d", "#181d26", "#0b0e13"):
        assert ratio(dark, bg) >= 4.5, (dark, bg)
