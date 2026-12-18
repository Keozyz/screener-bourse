"""Lot 1.1 : ombres des panneaux fermés, libellés anglais dans les fiches, formats de dates et de nombres,
formulation du portefeuille, hauteur des lignes de hausses et baisses sur mobile."""
import json
import os
import re

import pytest

import update_data as U
from chrome import Chrome, need_chrome, served
from jsengine import TPL, block, run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PL = "let LANG='fr';" + block("PLACES")


def companies():
    for p in ("data/screener.json", "web/data/main.json"):
        p = os.path.join(ROOT, p)
        if os.path.exists(p):
            return json.load(open(p, encoding="utf-8"))["companies"]
    pytest.skip("aucune collecte locale")


# ---------- libellés ----------

def test_every_industry_has_a_french_name():
    have = set(run(PL, "Object.keys(IND_FR)"))
    missing = sorted({c.get("industry") for c in companies() if c.get("industry")} - have)
    assert missing == [], f"industries sans traduction : {missing}"


def test_every_country_and_sector_has_an_english_name():
    cs = companies()
    en_c, en_s = set(run(PL, "Object.keys(COUNTRY_EN)")), set(run(PL, "Object.keys(SECTOR_EN)"))
    assert sorted({c["country"] for c in cs if c.get("country")} - en_c) == []
    assert sorted({c["sector"] for c in cs if c.get("sector")} - en_s) == []


def test_industry_by_language():
    assert run(PL, "[indName('Semiconductors','fr'),indName('Semiconductors','en'),indName('Inconnue XYZ','fr'),indName(null,'fr')]") == \
        ["Semi-conducteurs", "Semiconductors", "Inconnue XYZ", ""]


@pytest.mark.parametrize("hq,country,fr,en", [
    ("Santa Clara, California", "États-Unis", "Santa Clara, Californie", "Santa Clara, California"),
    ("West Falls Church, Virginia[2]", "États-Unis", "West Falls Church, Virginie", "West Falls Church, Virginia"),
    ("Dublin, Ireland", "États-Unis", "Dublin, Irlande", "Dublin, Ireland"),
    ("Munich, Allemagne", "Allemagne", "Munich, Allemagne", "Munich, Germany"),
    ("Tbilisi, Géorgie", "Géorgie", "Tbilisi, Géorgie", "Tbilisi, Georgia"),
    ("none", "États-Unis", "États-Unis", "United States"),
    (None, "Suisse", "Suisse", "Switzerland"),
])
def test_place_by_language(hq, country, fr, en):
    a = json.dumps(hq)
    assert run(PL, f"[placeName({a},'{country}','fr'),placeName({a},'{country}','en')]") == [fr, en]


def test_fiche_header_uses_localized_labels():
    hdr = re.search(r"esc\(DATA\.indices\[c\.index\]\)\} · .*?Prochains", TPL).group(0)
    assert "indName(c.industry" in hdr and "placeName(c.hq" in hdr and "sectorName(c.sector" in hdr
    assert "esc(c.industry" not in hdr and "esc(c.hq" not in hdr


def test_collection_cleans_footnotes():
    assert U.clean_place("Miami-Dade County, Florida[3]") == "Miami-Dade County, Florida"
    assert U.clean_place("none") is None and U.clean_place(None) is None


# ---------- formats ----------

def test_chart_collection_date_is_long_and_localized():
    assert "données de la collecte du ${esc(dateLong(DATA.generated))}" in TPL
    assert run("let LANG='fr';" + re.search(r"const dateLong=.*?\n", TPL).group(0), "dateLong('2026-12-16 20:57')") == "16 décembre 2026"


def test_index_cards_format_change_with_language_formatter():
    card = TPL[TPL.index("function idxCard(k){"):TPL.index("function", TPL.index("function idxCard(k){") + 10)]
    assert "toFixed" not in card and "pct(m.chg_1d,2,true)" in card


def test_portfolio_does_not_promise_real_time():
    pf = TPL[TPL.index('<h2>Mon portefeuille</h2>'):][:400]
    assert "temps réel" not in pf and "dernier cours de clôture" in pf


# ---------- ombres et zones tactiles (Chrome) ----------

pytestmark_site = pytest.mark.skipif(not os.path.exists(os.path.join(ROOT, "web/data/main.json")), reason="site local absent")
READY = "typeof ALL!=='undefined'&&ALL.length>1000&&typeof renderHome==='function'"
SHADOW = """(()=>{const v=e=>{const s=getComputedStyle(e);return {vis:s.visibility,sh:s.boxShadow};};
return {drawer:v(document.querySelector('#drawer')),side:v(document.querySelector('#side'))};})()"""


@need_chrome
@pytestmark_site
@pytest.mark.parametrize("w,h", [(390, 844), (1440, 900)])
def test_closed_panels_cast_no_shadow(w, h):
    with served(ROOT) as base, Chrome(w, h) as ch:
        if w < 700:
            ch.viewport(w, h, True)
        ch.goto(base + "/web/index.html", READY)
        ch.js("closeDetail&&closeDetail();document.body.classList.remove('sideopen');true")
        ch.wait("!document.querySelector('#drawer').classList.contains('open')")
        import time; time.sleep(0.4)  # fin de la transition
        r = ch.js(SHADOW)
        # fermé : invisible, donc aucune ombre peinte (le menu reste visible sur ordinateur, sans ombre)
        assert r["drawer"]["vis"] == "hidden"
        if w < 700:
            assert r["side"]["vis"] == "hidden"
        else:
            assert r["side"]["sh"] in ("none", "")
        # ouvert : l'ombre revient
        ch.js("openDetail(ALL[0].id);true")
        ch.wait("document.querySelector('#drawer').classList.contains('open')")
        time.sleep(0.4)
        assert ch.js("getComputedStyle(document.querySelector('#drawer')).visibility") == "visible"


@need_chrome
@pytestmark_site
def test_mobile_movers_rows_are_44px():
    with served(ROOT) as base, Chrome(390, 844) as ch:
        ch.viewport(390, 844, True)
        ch.goto(base + "/web/index.html", READY + "&&document.querySelector('.mvr')")
        hs = ch.js("[...document.querySelectorAll('.mvr')].filter(e=>e.offsetParent).map(e=>e.getBoundingClientRect().height)")
        assert hs and min(hs) >= 44
