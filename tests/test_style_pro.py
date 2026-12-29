"""Style « outil d'analyse » : pas de petites majuscules espacées, coins quasi carrés, pas d'ombres décoratives."""
import os
import re
import time

import pytest

import site_build as SB
from chrome import Chrome, need_chrome, served

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TPL = SB.template()
CSS = TPL[TPL.index("<style>"):TPL.index("</style>")]


def test_pas_de_majuscules_decoratives():
    assert "text-transform:uppercase" not in CSS


def test_coins_quasi_carres():
    rayons = [int(r) for r in re.findall(r"border-radius:(\d+)px", CSS)]
    assert rayons and max(rayons) <= 4


def test_pas_d_ombre_sur_les_panneaux():
    assert "--shadow:none" in CSS


def test_tendance_en_texte_simple():
    m = re.search(r"const trendTxt = .*", TPL).group(0)
    assert "▲" not in m and "▼" not in m


def _lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def _ratio(a, b):
    x, y = sorted([_lum(a), _lum(b)], reverse=True)
    return (x + 0.05) / (y + 0.05)


def _themes():
    """Jetons de couleur : clair, sombre du système, sombre choisi."""
    blocs = [b for b in re.findall(r"\{([^{}]*)\}", CSS) if "--bg:" in b and "--good:" in b]
    return [dict(re.findall(r"--([\w-]+):(#[0-9a-f]{6})", b)) for b in blocs]


def test_vert_et_rouge_de_bourse_adoucis():
    # hausse / baisse : vert et rouge adoucis (choix du 25/12/2026), en clair comme en sombre
    for v in ("--good:#0d7547", "--critical:#bd2f2e", "--good:#45b880", "--critical:#ec6a6c"):
        assert v in CSS
    for v in ("#16a34a", "#dc2626", "#22c55e", "#ef4444"):
        assert v not in TPL  # plus aucune ancienne teinte vive écrite en dur


def test_palette_lisible():
    themes = _themes()
    assert len(themes) == 3 and themes[1] == themes[2]  # les deux blocs sombres ne divergent pas
    for t in themes:
        for fond in ("bg", "surface", "surface-2", "surface-3"):
            for texte in ("text", "text-2", "text-3", "accent", "good-ink", "crit-ink", "warn-ink"):
                assert _ratio(t[texte], t[fond]) >= 4.5, (texte, fond, t[texte], t[fond])
        assert _ratio(t["on-accent"], t["accent-2"]) >= 4.5 and _ratio(t["field"], t["bg"]) >= 3
    for t, encre in zip(themes, ("#111111", "#ffffff", "#ffffff")):  # texte des cases de la carte
        for k in ("div-pos", "div-mid", "div-neg"):
            assert _ratio(encre, t[k]) >= 4.5, (k, t[k])


def test_couleur_reservee_aux_variations():
    m = TPL[TPL.index("const MET = {"):TPL.index("const VIEWS")]
    ratios, perfs = m.split('perf_1w:["1 sem."', 1)
    assert "pctC" not in ratios and "pctC" in perfs
    assert "'pos'" not in m and '"pos"' not in m
    t = TPL[TPL.index("function techTable"):]
    t = t[:t.index("\n}")]
    assert "'pos'" not in t and "'neg'" not in t
    k = TPL[TPL.index("function ktile("):]
    assert "critical" not in k[:k.index("\n}")] and "div-neg" not in k[:k.index("\n}")]


def test_cours_a_deux_decimales():
    assert "const d=2;" in re.search(r"const pxFmt=.*", TPL).group(0)
    assert "max-width:none" in re.search(r"\.mvr \.nm\{[^}]*\}", CSS).group(0)


def test_pas_de_lecture_dans_les_indicateurs_ni_ca_trimestriel_en_kpi():
    i = TPL.index("function techTable")
    assert "Lecture" not in TPL[i:TPL.index("\n}", i)]
    j = TPL.index("  sk:c=>{")
    assert "qBars(c)" not in TPL[j:TPL.index("\n  profile:", j)]


# ---------- Lot 2 : une seule échelle de tailles, de graisses et de rayons
def _valeurs(prop):
    return {v.replace("!important", "").strip() for v in re.findall(r"(?<![-\w])" + prop + r":([^;}\"]+)", CSS)}


def test_echelle_de_texte():
    px = {v for v in _valeurs("font-size") if re.fullmatch(r"[\d.]+px", v)}
    assert px <= {"11px", "12px", "13px", "14px", "16px", "22px"}, px
    js = {m for m in re.findall(r"font-size:([\d.]+)px", TPL[TPL.index("</style>"):])}
    assert js <= {"11", "12", "13", "16", "22"}, js
    assert _valeurs("font-weight") <= {"400", "500", "600", "400 700"}, _valeurs("font-weight")


def test_espacements_du_systeme():
    ecarts = {float(n) for v in _valeurs("gap") for n in re.findall(r"([\d.]+)px", v)}
    assert ecarts <= {0, 1, 2, 4, 8, 12, 16, 24}, ecarts


def test_un_seul_selecteur():
    m = re.search(r"\.sbtn button\.on,\.hseg button\.on,\.sopt button\.on,\.seg button\.on,\.atabs button\.on\{([^}]*)\}", CSS)
    assert m and "inset 0 -2px 0 var(--accent)" in m.group(1) and "background:none" in m.group(1)


@need_chrome
@pytest.mark.skipif(not os.path.exists(os.path.join(ROOT, "web/data/main.json")), reason="site local absent")
@pytest.mark.parametrize("w,mobile,attendu", [(1440, False, {11, 12}), (390, True, {12})])
def test_texte_des_graphiques_a_taille_reelle(w, mobile, attendu):
    # le texte d'un graphique étiré à la largeur de sa carte reste à 11 ou 12 px (12 sur téléphone)
    with served(ROOT) as base, Chrome(w, 900) as ch:
        ch.viewport(w, 900, mobile)
        ch.goto(base + "/web/index.html", "typeof ALL!=='undefined'&&ALL.length>1000")
        ch.js("openDetail('AAPL','health');true")
        ch.wait("[...document.querySelectorAll('#drawer svg[viewBox]')].some(e=>e.querySelector('text')&&e.style.getPropertyValue('--k'))", 15)
        r = ch.js("""[...new Set([...document.querySelectorAll('#drawer svg[viewBox] text')].filter(t=>t.getBoundingClientRect().width).map(t=>{
          const s=t.ownerSVGElement;return Math.round(parseFloat(getComputedStyle(t).fontSize)*s.getBoundingClientRect().width/s.viewBox.baseVal.width*10)/10}))]""")
        assert r and set(r) <= attendu, r


# ---------- Lot 3 : blocs sans cadre, menu de 184 px, en-tête d'une ligne, indicateurs en tables
def test_blocs_sans_cadre():
    for c in ("card", "hcard", "chartc"):
        r = [m.group(1) for m in re.finditer(r"(?<![\w. >+-])\." + c + r"\{([^}]*)\}", CSS)]
        assert any("border-top:1px solid var(--border)" in x for x in r), c
        assert not any(re.search(r"(?:^|;)(?:border|background):", x) for x in r), (c, r)


@need_chrome
@pytest.mark.skipif(not os.path.exists(os.path.join(ROOT, "web/data/main.json")), reason="site local absent")
def test_structure_de_la_fiche_et_du_menu():
    with served(ROOT) as base, Chrome(1440, 900) as ch:
        ready = "typeof ALL!=='undefined'&&document.querySelector('#tab-home .icard')"
        ch.goto(base + "/web/index.html", ready)
        ch.js("localStorage.setItem('level','adv');true")
        ch.goto(base + "/web/index.html", ready)
        assert ch.js("document.querySelector('#side').offsetWidth") == 184
        assert ch.js("[...document.querySelectorAll('#snav .ic')].every(e=>!e.offsetWidth)")
        # un seul titre visible par page
        for p in ("home", "ALL/list:all", "news", "pf", "wn", "cal", "al", "compare", "method"):
            ch.js(f"navTo('{p}');true")
            n = ch.js("[...document.querySelectorAll('.main h1:not(.sr),#ptitle')].filter(e=>e.offsetWidth).length")
            assert n == 1, (p, n)
        ch.js("openDetail('AAPL','health');true")
        ch.wait("document.querySelector('#dbody .kt')", 15)
        assert ch.js("document.querySelector('.dhead').offsetHeight") <= 49
        t = ch.js("document.querySelector('.dhead').innerText")
        assert all(x in t for x in ("MOAT", "IA :", "Prochains résultats", "clôture du")), t
        h = ch.js("[...document.querySelector('.ktiles .kth').children].map(e=>e.textContent)")
        assert h == ["Indicateur", "Société", "Médiane", "Percentile"]
        # chaque valeur est alignée à droite sous son en-tête
        r = ch.js("""(()=>{const t=document.querySelector('.ktiles'),R=e=>Math.round(e.getBoundingClientRect().right),H=[...t.querySelector('.kth').children].map(R);
          return [...t.querySelectorAll('.kt')].every(k=>[...k.children].slice(1).every((c,i)=>Math.abs(R(c)-H[i+1])<=1))})()""")
        assert r is True


# ---------- Lot 4 : accueil en tableau, étiquettes de la carte, un seul choix d'indice
@need_chrome
@pytest.mark.skipif(not os.path.exists(os.path.join(ROOT, "web/data/main.json")), reason="site local absent")
@pytest.mark.parametrize("w,mobile", [(1440, False), (1024, False), (390, True)])
def test_accueil(w, mobile):
    with served(ROOT) as base, Chrome(w, 900) as ch:
        ch.viewport(w, 900, mobile)
        ch.goto(base + "/web/index.html", "typeof ALL!=='undefined'&&document.querySelector('#hmSP .tm-cell')")
        assert ch.js("document.documentElement.scrollWidth-innerWidth") <= 0
        # chaque valeur du tableau est alignée à droite sous son en-tête
        n = ch.js("[...document.querySelectorAll('.ixt thead th')].filter(e=>e.offsetWidth).length")
        assert n == (4 if mobile else 10) and ch.js("document.querySelectorAll('.ixt tbody tr').length===IXK.length")
        assert ch.js("""(()=>{const R=e=>Math.round(e.getBoundingClientRect().right),H=[...document.querySelectorAll('.ixt thead th')].map(R);
          return [...document.querySelectorAll('.ixt tbody tr')].every(t=>[...t.children].every((c,i)=>R(c)===H[i]))})()""")
        # une étiquette de la carte n'est jamais plus large que sa case
        r = ch.js("""(()=>{const L=[...document.querySelectorAll('.hmap .tm-cell b')];
          return [L.length,L.filter(b=>{const x=b.getBoundingClientRect(),c=b.parentElement.getBoundingClientRect();return x.left<c.left||x.right>c.right}).map(b=>b.textContent)]})()""")
        assert r[0] > 0 and r[1] == [], r
        # un seul choix d'indice : il commande hausses, baisses, secteurs, agenda et signaux, et garde le curseur du clavier
        assert ch.js("document.querySelectorAll('#tab-home .hix').length") == 1
        ch.js("document.querySelector('[data-hix=STOXX600]').click();true")
        assert ch.js("document.activeElement.dataset.hix") == "STOXX600"
        assert ch.js("[...document.querySelectorAll('#tab-home .mvr')].every(e=>inIx(BYID[e.dataset.open],'STOXX600'))")


# ---------- Lot 5 : liste sur téléphone, trois colonnes dans l'écran, filtres et sélections repliés
@need_chrome
@pytest.mark.skipif(not os.path.exists(os.path.join(ROOT, "web/data/main.json")), reason="site local absent")
@pytest.mark.parametrize("w", [390, 360])
def test_liste_telephone(w):
    over = "(()=>{const b=document.querySelector('.tablebox');return [b.scrollWidth-b.clientWidth,document.documentElement.scrollWidth-innerWidth]})()"
    heads = "[...document.querySelectorAll('#tbl thead th')].filter(e=>e.offsetWidth).map(e=>e.dataset.k)"
    vis = "(s=>[...document.querySelectorAll(s)].filter(e=>e.offsetParent).length)"
    with served(ROOT) as base, Chrome(w, 844) as ch:
        ch.viewport(w, 844, True)
        ch.goto(base + "/web/index.html", "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('.ixt')")
        assert ch.js(vis + "('.gsearch')") == 0  # la recherche est dans la barre du bas
        for nav in ("ALL/list:all", "ALL/preset:garp", "ALL/theme:compounders", "watch"):  # « watch » : liste vide
            ch.js(f"navTo('{nav}');true")
            assert max(ch.js(over)) <= 0, nav
            assert ch.js(heads) == ["ticker", "last_px", "chg_1d"] + (["wl_perf"] if nav == "watch" else []), nav
        ch.js("['AAPL','MC.PA','STAN.L'].forEach(i=>toggleWL(i));navTo('watch');true")
        assert max(ch.js(over)) <= 0 and ch.js("document.querySelectorAll('#tbl tbody tr[data-id]').length") == 3
        ch.js("wlClear();navTo('ALL/list:all');true")
        assert ch.js("[...new Set([...document.querySelectorAll('#tbl tbody tr[data-id]')].map(e=>e.getBoundingClientRect().height))]") == [44]
        # symbole et nom alignés sous l'en-tête, ni étoile ni « + » dans la liste
        assert ch.js("""(()=>{const X=e=>{const r=document.createRange();r.selectNodeContents(e);return Math.round(r.getBoundingClientRect().left)},h=X(document.querySelector('#tbl th[data-k=ticker]'));
          return [...document.querySelectorAll('#tbl .tk,#tbl .nm')].every(e=>Math.abs(X(e)-h)<=1)})()""")
        assert ch.js(vis + "('#tbl .wlb,#tbl .cmpb')") == 0
        # Filtres : tout est replié, puis menus, champ et sélections apparaissent ; aucun menu vide
        z = "#tab-list .bar select,#q,#presets .chip"
        assert ch.js(vis + f"('{z}')") == 0
        ch.js("$('#fBtn').click();true")
        assert ch.js("$('#fBtn').getAttribute('aria-expanded')") == "true" and ch.js(vis + "('#q')") == 1 and ch.js(vis + "('#presets .chip')") > 10
        assert ch.js("[...document.querySelectorAll('#tab-list .bar select')].filter(e=>e.offsetParent&&!e.selectedOptions[0].textContent.trim()).length") == 0
        assert max(ch.js(over)) <= 0
        ch.js("$('#presets [data-k=garp]').click();true")
        assert ch.js("$('#fBtn b').textContent") == "1" and ch.js("$('#ptitle').textContent") == "Qualité à prix raisonnable"


# ---------- Lot 6 : dates, durées, pluriels et pourcentages au même format ; états vides avec une action
@need_chrome
@pytest.mark.skipif(not os.path.exists(os.path.join(ROOT, "web/data/main.json")), reason="site local absent")
@pytest.mark.parametrize("lang", ["fr", "en"])
def test_libelles_et_etats_vides(lang):
    fr = lang == "fr"
    ready = "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('.ixt')"
    txt = "(()=>{const r=document.querySelector('#drawer.open')||document.querySelector('.main');return r.innerText})()"
    with served(ROOT) as base, Chrome(1440, 900) as ch:
        ch.goto(base + "/web/index.html", "true")
        ch.js(f"localStorage.setItem('lang','{lang}');localStorage.setItem('level','adv');true")
        ch.goto(base + "/web/index.html", ready)
        for go in ("navTo('home')", "navTo('news')", "navTo('ALL/list:all');st.view='sector';renderTable()", "st.view='valuation';renderTable()",
                   "st.view='risk';renderTable()", "navTo('etf')", "navTo('method')", "openDetail('AAPL','sk')", "openDetail('AAPL','gen')"):
            ch.js(go + ";true")
            time.sleep(.3)
            t = ch.js(txt)
            assert not re.search(r"\b20\d\d-\d\d-\d\d\b", t), (go, re.findall(r".{30}\b20\d\d-\d\d-\d\d\b", t)[:3])
            bad = re.findall(r".{20}\d[ ]?%" if fr else r".{20}(?:\d[ \u202f\u00a0]%|\d,\d{1,2}%)", t)
            assert not bad, (go, bad[:3])
            if not fr:
                assert not re.search(r"\bil y a\b|\b(?:Since 1 Jan|Year to date|1Y)\b", t), go
        assert ch.js("[plur(0,'an'),plur(1,'an'),plur(1.5,'an'),plur(2,'an')]") == (["an", "an", "an", "ans"] if fr else ["ans", "an", "ans", "ans"])
        # états vides : une phrase et une action qui mène quelque part, alignées à gauche
        ch.js("closeDetail();wlClear();true")
        for go, box in (("navTo('watch')", "#tbl tr.empty"), ("navTo('al')", "#tab-al .wnempty"), ("navTo('wn')", "#tab-wn .wnempty"), ("navTo('pf')", "#tab-pf .pfhero")):
            ch.js(go + ";true")
            r = ch.js(f"(()=>{{const b=document.querySelector('{box}'),a=b.querySelector('.abtn'),p=b.querySelector('p');return [Math.round(a.getBoundingClientRect().left-p.getBoundingClientRect().left),getComputedStyle(b).textAlign,!!a.closest('[data-nav-go],[data-acct-open]')]}})()")
            assert r[0] == 0 and r[1] != "center" and r[2], (go, r)
        ch.js("navTo('ALL/list:all');st.q='zzzz';renderTable();document.querySelector('#tbl tr.empty .abtn').click();true")
        assert ch.js("st.q===''&&document.querySelectorAll('#tbl tbody tr[data-id]').length") == 100
