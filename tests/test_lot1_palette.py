"""Lot 1.3 : palette de recherche (/, Ctrl+K, Cmd+K) — résultats, schéma ARIA combobox, clavier seul."""
import os
import time

import pytest

from chrome import Chrome, need_chrome, served
from jsengine import TPL, block, run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS = block("SEARCH") + block("CMDK")
CO = """[{id:'OR.PA',ticker:'OR',name:"L'Oréal",industry:'Household & Personal Products',mcap:2e11},
 {id:'GLE.PA',ticker:'GLE',name:'Société Générale',industry:'Banks - Diversified',mcap:3e10},
 {id:'NVDA',ticker:'NVDA',name:'NVIDIA Corporation',industry:'Semiconductors',mcap:4e12},
 {id:'NVO',ticker:'NVO',name:'Novo Nordisk',industry:'Drug Manufacturers - General',mcap:3e11}]"""
PAGES = "[{t:'page',key:'home',label:'Accueil'},{t:'page',key:'SP500/map',label:'Carte du marché',sub:'S&P 500'},{t:'page',key:'method',label:'Méthodologie & glossaire'}]"
ACTS = "[{t:'act',a:'wl',id:'NVDA',label:'Ajouter à ma liste : NVDA'},{t:'act',a:'cmp',id:'NVDA',label:'Comparer : NVDA'}]"


def find(q):
    return run(JS, f"ckFind({q!r},{{co:{CO},pages:{PAGES},acts:{ACTS},rank:rankQ}}).map(r=>r.t+':'+(r.t==='act'?r.a:(r.id||r.key)))")


def test_accents_and_apostrophes_ignored():
    assert find("societe gen")[0] == "co:GLE.PA"
    assert find("loreal")[0] == "co:OR.PA" and find("l'oreal")[0] == "co:OR.PA" and find("L’Oréal")[0] == "co:OR.PA"


def test_ticker_first_then_size():
    assert [x for x in find("nv") if x.startswith("co:")][:2] == ["co:NVDA", "co:NVO"]  # même rang (ticker commençant par nv) : la plus grosse d'abord


def test_pages_and_actions():
    assert "page:SP500/map" in find("carte") and "page:method" in find("glossaire")
    assert find("comparer") == ["act:cmp"]
    assert find("semi-conducteurs") == ["co:NVDA"]  # industrie traduite cherchable
    assert find("") == ["act:wl", "act:cmp", "page:home", "page:SP500/map", "page:method"]  # sans saisie : actions et pages


def test_combobox_markup():
    for a in ('role="combobox"', 'aria-controls="ckList"', 'aria-autocomplete="list"', 'role="listbox"', 'aria-activedescendant'):
        assert a in TPL
    assert "'#cmdk.open'" in TPL  # focus piégé dans la palette


# ---------- clavier (Chrome) ----------

READY = "typeof ALL!=='undefined'&&ALL.length>1000&&typeof ckOpen==='function'"
site = pytest.mark.skipif(not os.path.exists(os.path.join(ROOT, "web/data/main.json")), reason="site local absent")


@need_chrome
@site
def test_keyboard_only_flow():
    with served(ROOT) as base, Chrome(1440, 900) as ch:
        ch.goto(base + "/web/index.html", READY)
        ch.js("document.body.focus();true")
        ch.key("/")
        assert ch.js("document.querySelector('#cmdk').classList.contains('open')&&document.activeElement.id==='ckIn'")
        ch.cmd("Input.insertText", {"text": "nvda"})
        ch.wait("document.querySelectorAll('#ckList li[role=option]').length>0")
        assert ch.js("document.querySelector('#ckIn').getAttribute('aria-activedescendant')") == "ck0"
        ch.key("ArrowDown"); ch.key("ArrowUp")
        assert ch.js("document.querySelector('#ck0').getAttribute('aria-selected')") == "true"
        ch.key("Enter")
        ch.wait("document.querySelector('#drawer').classList.contains('open')")
        assert ch.js("window._dc&&window._dc.id") == "NVDA" and not ch.js("document.querySelector('#cmdk').classList.contains('open')")
        # Ctrl+K dans la fiche : actions sur la société ouverte ; Échap ferme la palette sans fermer la fiche
        ch.cmd("Input.dispatchKeyEvent", {"type": "keyDown", "key": "k", "code": "KeyK", "modifiers": 2, "windowsVirtualKeyCode": 75})
        ch.cmd("Input.dispatchKeyEvent", {"type": "keyUp", "key": "k", "code": "KeyK", "modifiers": 2, "windowsVirtualKeyCode": 75})
        ch.wait("document.querySelector('#cmdk').classList.contains('open')")
        assert "NVDA" in ch.js("document.querySelector('#ck0').textContent")
        ch.key("Escape")
        time.sleep(0.1)
        assert not ch.js("document.querySelector('#cmdk').classList.contains('open')")
        assert ch.js("document.querySelector('#drawer').classList.contains('open')")


@need_chrome
@site
def test_shortcut_ignored_while_typing():
    with served(ROOT) as base, Chrome(1440, 900) as ch:
        ch.goto(base + "/web/index.html", READY)
        ch.js("document.querySelector('#gq').focus();true")
        ch.key("/")
        assert not ch.js("document.querySelector('#cmdk').classList.contains('open')")
