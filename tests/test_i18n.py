"""Lot 1.2 : version anglaise — dictionnaire, formats, détection du français codé en dur, parcours du site en anglais."""
import site_build as SB
import json
import os
import re
import time
import subprocess
import sys

import pytest

from chrome import Chrome, need_chrome, served, SLOW
from jsengine import TPL, block, run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EN = json.load(open(os.path.join(ROOT, "i18n", "en.json"), encoding="utf-8"))
STUB = ("var store={get:k=>({feat_i18n:'1',lang:'en'})[k]||null,set(){}},navigator={language:'fr-FR'},"
        "esc=s=>String(s);")
I18N = STUB + block("I18N")


def tr(s, extra=None):
    d = json.dumps(extra or {}, ensure_ascii=False)
    return run(I18N, f"(Object.assign(I18N.en,{d}),tr({json.dumps(s, ensure_ascii=False)}))")


def test_dictionary_placeholders_match():
    for k, v in EN.items():
        assert sorted(set(re.findall(r"\{\d+\}", k))) == sorted(set(re.findall(r"\{\d+\}", v))), k
        assert v.strip(), k


def test_dictionary_is_built_from_parts():
    out = subprocess.run([sys.executable, os.path.join(ROOT, "i18n", "build_en.py")], capture_output=True, text=True)
    assert out.returncode == 0 and "repères différents" not in out.stderr and "traductions différentes" not in out.stderr, out.stderr
    assert json.load(open(os.path.join(ROOT, "i18n", "en.json"), encoding="utf-8")) == EN


def test_no_hardcoded_french_without_translation():
    out = subprocess.run([sys.executable, os.path.join(ROOT, "i18n", "hardcoded.py")], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout[:3000]


def test_neutral_vocabulary():
    bad = re.compile(r"\b(acheter|vendre|opportunit\w*|à saisir|top picks?)\b", re.I)
    for f, txt in (("src/", SB.template()), ("knowledge.py", open(os.path.join(ROOT, "knowledge.py"), encoding="utf-8").read())):
        txt = re.sub(r"/\^\(a\|achat\|b\|buy\|acheter\)\$/|/\^\(v\|vente\|s\|sell\|vendre\)\$/", "", txt)  # lecture d'un CSV importé
        assert not bad.findall(txt), (f, bad.findall(txt)[:5])
    for k, v in EN.items():
        assert not re.search(r"\b(opportunit\w*|top picks?|must[- ]buy)\b", v, re.I), v


def test_tokenizer_and_tr():
    assert run(I18N, "i18nKey('Séance du 16 déc. 2026 à 20 h 57')[0]") == "Séance du {0}"
    assert run(I18N, "i18nKey('▲ 320 en hausse · +1,22 % · 1,2 Md$')[0]") == "▲ {0} en hausse · {1} · {2}"
    assert run(I18N, "i18nKey('Ma liste : '+dv('NVDA'))[0]") == "Ma liste : {0}"
    assert tr("  Séance du 16 Dec 2026 at 20:57 ", {"Séance du {0}": "Session of {0}"}) == "  Session of 16 Dec 2026 at 20:57 "
    assert tr("Ma liste : \u2068AAPL\u2069", {"Ma liste : {0}": "My list: {0}"}) == "My list: \u2068AAPL\u2069"
    assert tr("Texte inconnu du dictionnaire") == "Texte inconnu du dictionnaire"
    assert run(I18N, "(tr('Texte inconnu du dictionnaire'),[...I18N_MISS])") == ["Texte inconnu du dictionnaire"]


def test_number_and_date_formats_follow_language():
    fmt = ("var st={ccy:'USD'},DATA={fx:{EUR:1.08}};" + re.search(r"const nul = .*?;.*?\n", TPL).group(0)
           + re.search(r"const D = .*?;\n", TPL).group(0))
    pl = re.search(r"const plain = .*?\n", TPL).group(0)
    en = "var LOC='en-GB',LANG='en';" + fmt + block("FMT") + pl
    fr = "var LOC='fr-FR',LANG='fr';" + fmt + block("FMT") + pl
    assert run(en, "fr(1234.5,1)") == "1,234.5" and run(fr, "fr(1234.5,1)") == "1\u202f234,5"
    assert run(en, "plain(pct(0.0122,2,true))") == "+1.22%" and run(fr, "plain(pct(0.0122,2,true))") == "+1,22\u202f%"
    assert "bn" in run(en, "plain(money(1.2e9))") and "Md" in run(fr, "plain(money(1.2e9))")


def test_password_page_in_both_languages():
    import encrypt_page as E
    fr = E.password_page(b"0" * 16, site=True, i18n=False)
    en = E.password_page(b"0" * 16, site=True, i18n=True)
    js = lambda page, lang, nav: run(
        f"var localStorage={{getItem:k=>k==='lang'?{json.dumps(lang)}:null}},navigator={{language:'{nav}'}},"
        "document={documentElement:{},querySelectorAll:()=>[],getElementById:()=>({setAttribute(){}})};"
        + re.search(r"/\*PL>\*/([\s\S]*?)/\*<PL\*/", page).group(1), "[PL,T.open,T.bad]")
    assert js(fr, "en", "en-US") == ["fr", "Ouvrir", "Mot de passe incorrect."]  # version anglaise désactivée : français
    assert js(en, None, "en-US") == ["en", "Open", "Incorrect password."]
    assert js(en, None, "fr-FR")[0] == "fr" and js(en, "fr", "en-US")[0] == "fr"  # choix mémorisé prioritaire
    assert E.i18n_flag("const FEATURES={i18n:true};") is True and E.i18n_flag("const FEATURES={i18n:false};") is False


def _open(ch, base, lang):
    ch.goto(base + "/web/index.html", "true")
    ch.js(f"localStorage.clear();localStorage.setItem('feat_i18n','1');localStorage.setItem('lang','{lang}');true")
    ch.goto(base + "/web/index.html", "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('#tab-home .icard')")


# texte visible hors données (.notr) : le français se repère à ses accents et mots courts
VISIBLE = r"""(()=>{const out=[];const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT,{acceptNode:n=>{
  const p=n.parentElement;if(!p||p.closest('.notr,[translate="no"],script,style,[hidden]'))return NodeFilter.FILTER_REJECT;
  const r=p.getClientRects();return r.length?NodeFilter.FILTER_ACCEPT:NodeFilter.FILTER_REJECT;}});
  // données (noms de sociétés, tickers, sources d'articles) : gardées telles quelles, hors contrôle de langue
  const data=new Set();ALL.forEach(c=>{data.add(c.name);data.add(c.ticker);});NEWS.forEach(it=>{if(it.s){data.add(it.s);data.add(tr(it.s));}});
  let n;while((n=w.nextNode())){const s=n.nodeValue.replace(/\s+/g,' ').trim();if(s&&!data.has(s)&&RX.test(s))out.push(s);}return [...new Set(out)];})()"""
FR_RX = r"/[àâçéèêëîïôûùüÿœ]|\b(?:le|la|les|des|du|une|et|sur|dans|pour|avec|sans|est|sont|aux|cette|qui)\b/i"
EN_RX = r"/\b(?:the|and|with|from|of the|data|revenue|earnings|growth|price|stocks?|companies|sector)\b/i"


@need_chrome
@pytest.mark.parametrize("tab", ["home", "fiche"])
def test_english_pages_have_no_french(tab):
    with served(ROOT) as base, Chrome(1440, 1000) as ch:
        _open(ch, base, "en")
        assert ch.js("document.documentElement.lang") == "en"
        if tab == "fiche":
            ch.js("openDetail('MC.PA');true")
            ch.wait("document.querySelector('#drawer').classList.contains('open')&&document.querySelector('#drawer .dtabs')")
            for t in ch.js("DTABS.map(d=>d[0])"):
                ch.js(f"st.dtab='{t}';renderDTab(window._dc);true")
                time.sleep(0.4)
                left = ch.js(VISIBLE.replace("RX", FR_RX))
                assert left == [], (t, left[:10])
        else:
            assert ch.js(VISIBLE.replace("RX", FR_RX)) == []
        assert ch.js("[...I18N_MISS]") == []


@need_chrome
def test_french_stock_page_has_no_english_interface_text():
    with served(ROOT) as base, Chrome(1440, 1000) as ch:
        _open(ch, base, "fr")
        assert ch.js("document.documentElement.lang") == "fr"
        ch.js("openDetail('AAPL');true")
        ch.wait("document.querySelector('#drawer').classList.contains('open')&&document.querySelector('#drawer .dtabs')")
        for t in ch.js("DTABS.map(d=>d[0])"):
            if t == "news":
                continue  # titres d'articles : données, dans leur langue d'origine (libellé « EN »)
            ch.js(f"st.dtab='{t}';renderDTab(window._dc);true")
            time.sleep(0.4)
            left = ch.js(VISIBLE.replace("RX", EN_RX))
            assert left == [], (t, left[:10])


@need_chrome
def test_language_setting_and_performance_in_english():
    with served(ROOT) as base, Chrome(1440, 1000) as ch:
        _open(ch, base, "en")
        assert ch.js("$('#sgLang').hidden") is False
        assert ch.js("document.querySelector('#optLang button.on').dataset.v") == "en"
        r = ch.js("""(()=>{const lay=()=>document.body.offsetHeight,T=f=>{const t=performance.now();f();lay();return performance.now()-t;};
          const med=a=>a.sort((x,y)=>x-y)[a.length>>1];navTo('SP500/list:all');lay();
          const list=[];for(let i=0;i<7;i++){tblDirty();list.push(T(renderTable));}
          const w=[];for(let i=0;i<5;i++)w.push(T(()=>setWeights({...WCUR,growth:10+i},false)));
          return {list:med(list),weights:med(w)};})()""")
        ids = ["AAPL", "MSFT", "JPM"] + ch.js("ALL.filter(c=>c.index==='STOXX600').slice(0,2).map(c=>c.id)")
        ch.js(f"Promise.all({ids}.map(id=>ensureDetail(BYID[id]))).then(()=>true)")  # détail chargé (réseau exclu)
        r["open"] = ch.js("""(()=>{const T=f=>{const t=performance.now();f();document.body.offsetHeight;return performance.now()-t;};
          const a=%s.map(id=>{const t=T(()=>openDetail(id));closeDetail();return t;});return a.sort((x,y)=>x-y)[a.length>>1];})()""" % ids)
        print("EN", r)
        assert r["list"] < 50 * SLOW and r["weights"] < 150 * SLOW and r["open"] < 200 * SLOW, r


@need_chrome
@pytest.mark.parametrize("nav,want", [("fr-FR,fr", "fr"), ("en-US,en", "en"), ("de-DE,de", "en")])
def test_first_visit_follows_browser_language(nav, want):
    with served(ROOT) as base, Chrome(1280, 900) as ch:
        ch.cmd("Network.setUserAgentOverride", {"userAgent": ch.js("navigator.userAgent"), "acceptLanguage": nav})
        ch.goto(base + "/web/index.html", "true")
        ch.js("localStorage.clear();true")
        ch.goto(base + "/web/index.html", "typeof ALL!=='undefined'&&document.querySelector('#tab-home .icard')")
        assert ch.js("FEATURES.i18n") is True and ch.js("$('#sgLang').hidden") is False
        assert ch.js("document.documentElement.lang") == want
        ch.js(f"setLang('{'fr' if want == 'en' else 'en'}')")  # choix mémorisé : prioritaire sur le navigateur
        ch.wait("typeof ALL!=='undefined'&&document.querySelector('#tab-home .icard')&&document.documentElement.lang!=='%s'" % want)
        assert ch.js("localStorage.getItem('lang')") == ("fr" if want == "en" else "en")


@need_chrome
def test_palette_finds_english_words_in_english():
    with served(ROOT) as base, Chrome(1440, 1000) as ch:
        _open(ch, base, "en")
        got = ch.js("['market map','glossary','portfolio','settings'].map(q=>(ckFind(q,{co:ALL,pages:ckPages(),acts:[],rank:rankQ})[0]||{}).key)")
        assert all(got) and len(set(got)) == 4, got
