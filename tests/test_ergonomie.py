"""Partie 5 : ergonomie (points 23 à 29), mesurée dans Chrome."""
import os
import time

import pytest
from chrome import ROOT, Chrome, chrome_path, served
from jsengine import block, run

need = pytest.mark.skipif(chrome_path() is None or not os.path.exists(os.path.join(ROOT, "web", "index.html")), reason="Chrome ou page absents")
READY = "typeof ALL!=='undefined'&&ALL.length>1000&&document.querySelector('#tab-home .icard')"
# rapport de contraste du texte d'un élément sur son fond réel (couleurs semi-transparentes composées)
CONTRAST = """(sel=>{const e=document.querySelector(sel),P=s=>{const m=s.match(/[\\d.]+/g).map(Number);return [m[0],m[1],m[2],m.length>3?m[3]:1]};
const L=c=>{const f=c.slice(0,3).map(v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)});return .2126*f[0]+.7152*f[1]+.0722*f[2]};
let bg=[255,255,255,0],st=[];for(let n=e;n;n=n.parentElement){const c=P(getComputedStyle(n).backgroundColor);st.push(c);if(c[3]===1)break;}
bg=st.pop();while(st.length){const c=st.pop();bg=bg.map((v,i)=>i<3?c[i]*c[3]+v*(1-c[3]):1);}
const a=L(P(getComputedStyle(e).color)),b=L(bg);return (Math.max(a,b)+.05)/(Math.min(a,b)+.05)})"""
# côté de la zone qui répond au clic, mesuré depuis le centre
HIT = """(e=>{const r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2,ok=(a,b)=>{const t=document.elementFromPoint(a,b);return !!t&&(t===e||e.contains(t))};
let w=0,h=0;for(let i=0;i<60&&ok(x-i,y);i++)w++;for(let i=1;i<60&&ok(x+i,y);i++)w++;for(let i=0;i<60&&ok(x,y-i);i++)h++;for(let i=1;i<60&&ok(x,y+i);i++)h++;return [w,h,r.width]})"""


@pytest.fixture(scope="module")
def desk():
    if chrome_path() is None:
        pytest.skip("Chrome absent")
    with served(ROOT) as b, Chrome(1440, 900) as ch:
        ch.goto(b + "/web/index.html", READY)
        yield ch


@pytest.fixture(scope="module")
def phone():
    if chrome_path() is None:
        pytest.skip("Chrome absent")
    with served(ROOT) as b, Chrome(390, 844) as ch:
        ch.goto(b + "/web/index.html", READY)
        yield ch


@need
def test_compare_button_is_readable_in_both_themes(desk):
    for theme in ("light", "dark"):
        desk.js(f"document.documentElement.dataset.theme='{theme}';CMP=[];openDetail('AAPL');true")
        desk.wait("document.querySelector('#chCmpBtn')")
        assert desk.js(CONTRAST + "('#chCmpBtn')") >= 4.5, theme
        desk.js("document.querySelector('#chCmpBtn').click();true")
        desk.wait("document.querySelector('#chCmpPop .tbtn')")
        assert desk.js(CONTRAST + "('#chCmpPop .tbtn')") >= 4.5, theme
        desk.js("document.querySelector('#chCmpPop .tbtn').click();true")
        assert desk.js(CONTRAST + "('#chCmpPop .tbtn.on')") >= 4.5, theme
        desk.js("document.querySelector('#chCmpPop .tbtn.on').click();closeDetail();true")
    desk.js("document.documentElement.dataset.theme='light';true")


@need
def test_view_label_is_hidden_with_its_menu(desk):
    desk.js("closeDetail();document.body.classList.remove('beg');document.querySelector('#view').classList.remove('adv');navTo('SP500/list:all');true")
    vis = "[...document.querySelectorAll('#tab-list .bar .lbl')].filter(e=>e.offsetParent&&e.textContent.trim()==='Vue').length"
    assert desk.js("document.querySelector('#view').offsetParent!==null") and desk.js(vis) == 1
    desk.js("document.body.classList.add('beg');document.querySelector('#view').classList.add('adv');true")
    try:
        assert desk.js("document.querySelector('#view').offsetParent===null") and desk.js(vis) == 0
    finally:
        desk.js("document.body.classList.remove('beg');document.querySelector('#view').classList.remove('adv');true")


@need
def test_essential_columns_fit_at_1440(desk):
    desk.js("st.watch=false;st.view='essential';navTo('SP500/list:all');true")
    r = desk.js("(()=>{const B=document.querySelector('#tab-list .tablebox').getBoundingClientRect();return [...document.querySelectorAll('#tbl th[data-k]')].map(t=>[t.dataset.k,t.getBoundingClientRect().right<=B.right+1])})()")
    keys = [k for k, _ in r]
    assert keys == ["ticker", "sector", "last_px", "chg_1d", "mcap", "pe", "rev_growth", "roic", "fcf_yield", "upside", "trend", "spark", "moat", "ai"]
    assert all(ok for k, ok in r if k in keys[:10]), r


def test_live_needs_a_known_previous_close():
    js = block("LIVE")
    pre = "const LOC='fr-FR';const liveMk0=0;"
    r = run(pre + js, "(()=>{const B={A:{id:'A',last_date:null,last_px:10},B:{id:'B',last_date:'2026-12-22',last_px:10}};"
                      "const d={at:'2026-12-23 14:20',q:{A:[11,.1,'2026-12-23'],B:[11,.1,'2026-12-22']}};liveApply(d,B);const n=[LIVEAT,Object.keys(LIVEQ).length];"
                      "d.q.B[2]='2026-12-23';liveApply(d,B);return [n,LIVEAT,Object.keys(LIVEQ)]})()")
    assert r == [[None, 0], "2026-12-23 14:20", ["B"]]


@need
def test_session_mention_only_when_a_shown_company_is_live(desk):
    desk.js("window._m=liveMap();liveApply({at:'2099-01-02 14:20',q:{'^GSPC':[7000,.01,'2099-01-02']}},_m);document.querySelector('#mapMetric').value='chg_1d';navTo('SP500/map');renderMap();true")
    assert desk.js("document.querySelector('#mapLive').textContent") == ""
    desk.js("liveApply({at:'2099-01-02 14:20',q:{AAPL:[300,.01,'2099-01-02']}},_m);renderMap();true")
    assert "en séance" in desk.js("document.querySelector('#mapLive').textContent")
    desk.js("liveApply({},_m);renderMap();true")


@need
def test_watchlist_banner_tells_where_the_list_is_kept(desk):
    desk.js("window._s=ACCT.s;ACCT.s=null;WL.set('AAPL',{id:'AAPL',d:'2026-12-01',px:200});st.watch=true;wlBanner();true")
    t = desk.js("document.querySelector('#wlBanner').textContent")
    assert "Gardée dans ce navigateur" in t and "STOXX" not in t
    desk.js("ACCT.s={user:{id:'t',email:'a@b.c'}};wlBanner();true")
    t = desk.js("document.querySelector('#wlBanner').textContent")
    assert "navigateur" not in t and "votre compte" in t
    desk.js("ACCT.s=window._s;WL.delete('AAPL');st.watch=false;wlBanner();true")


@need
def test_click_zones_are_larger_than_the_icons(desk, phone):
    desk.js("closeDetail();document.body.classList.remove('beg');document.querySelector('#view').classList.remove('adv');navTo('SP500/list:all');true")
    for sel, w in (("#tbl .wlb", 24), ("#tbl .cmpb", 24)):
        r = desk.js(HIT + f"(document.querySelector('{sel}'))")
        assert min(r[:2]) >= w, (sel, r)
    phone.js("openDetail('AAPL','fond');true")
    phone.wait("document.querySelector('#dbody .qi')")
    time.sleep(.5)  # fin du glissement de la fiche
    for sel in (".dact .wlbtn", ".dact [data-cmp]"):  # sur téléphone, l'étoile et le comparateur sont dans la fiche
        r = phone.js(HIT + f"(document.querySelector('{sel}'))")
        assert min(r[:2]) >= 40, (sel, r)
    r = phone.js("(()=>{const q=[...document.querySelectorAll('#dbody .qi')].find(e=>{const r=e.getBoundingClientRect();return r.width});q.scrollIntoView({block:'center'});return " + HIT + "(q)})()")
    assert r[2] <= 16 and min(r[:2]) >= 28, r
    phone.js("closeDetail();true")


@need
def test_phone_etf_filters_are_folded(phone):
    phone.js("navTo('etf');true")
    n = "[...document.querySelectorAll('#tab-etf .ntool select')].filter(e=>e.offsetParent).length"
    assert phone.js(n) == 0 and phone.js("document.querySelector('#etQ').offsetParent!==null")
    phone.js("document.querySelector('#etF').click();true")
    assert phone.js(n) == 8 and phone.js("document.querySelector('#etF').getAttribute('aria-expanded')") == "true"
    phone.js("const s=document.querySelector('[data-etfk=etz]');s.value='US';s.onchange();true")
    assert phone.js("document.querySelector('#etF').textContent").strip().endswith("1") and phone.js(n) == 8
    phone.js("st.etz='';st.etopen=false;renderEtf();true")


@need
def test_phone_comparator_tray_is_one_line(phone):
    phone.js("navTo('SP500/list:all');CMP=['AAPL','MSFT','MC.PA','NVDA'];cmpTray();true")
    h = phone.js("document.querySelector('#cmpTray').offsetHeight")
    assert h <= 60, h
    phone.js("cmpTray('AAPL ajouté à votre liste.','AAPL');true")
    assert phone.js("document.querySelector('#cmpTray').offsetHeight") <= 60
    r = phone.js("(()=>{const t=document.querySelector('#cmpTray').getBoundingClientRect(),g=document.querySelector('#cmpTray .go').getBoundingClientRect();return g.right<=t.right&&t.right<=innerWidth})()")
    assert r is True
    phone.js("CMP=[];cmpTray();true")


@need
def test_phone_company_header_is_short(phone):
    for i in ("AAPL", "MC.PA", "CSPX.L"):
        phone.js(f"openDetail('{i}');true")
        phone.wait("document.querySelector('.dhead .dact')")
        r = phone.js("(()=>{const h=document.querySelector('.dhead'),a=document.querySelector('.dact');return [h.offsetHeight,new Set([...a.children].map(b=>b.offsetTop)).size,getComputedStyle(a).overflowX,document.documentElement.scrollWidth-innerWidth]})()")
        assert r[0] <= 230 and r[1] == 1 and r[2] == "auto" and r[3] <= 0, (i, r)
        assert "sans recommandation" in phone.js("document.querySelector('#drawer').innerText")
    phone.js("closeDetail();true")


@need
def test_phone_comparator_shows_every_company_without_scrolling(phone):
    for L in ("['AAPL','MSFT','MC.PA']", "['AAPL','MSFT','MC.PA','005930']", "['AAPL','SHEL.L','MC.PA','NVDA']"):
        phone.js(f"CMP={L}.filter(i=>BYID[i]);switchTab('compare');renderCompare();true")
        phone.wait("document.querySelector('table.cmp')")
        r = phone.js("(()=>{const w=document.querySelector('.cmpwrap'),c=[...document.querySelectorAll('table.cmp td,table.cmp th')].filter(e=>e.offsetParent&&e.scrollWidth>e.clientWidth+1);return [w.scrollWidth-w.clientWidth,c.map(e=>e.textContent.slice(0,30)),[...document.querySelectorAll('table.cmp td')].every(e=>parseFloat(getComputedStyle(e).fontSize)>=12)]})()")
        assert r[0] <= 0 and r[1] == [] and r[2], r
    phone.js("CMP=[];cmpTray();true")


@need
def test_phone_compare_menu_stays_on_screen(phone):
    # barre de défilement qui prend de la place (Windows, Linux) : la fiche ne sort pas de l'écran
    phone.js("(()=>{const s=document.createElement('style');s.id='sbw';s.textContent='::-webkit-scrollbar{width:15px;height:15px}html{overflow-y:scroll}';document.head.prepend(s);return 1})()")
    phone.js("openDetail('AAPL');true")
    phone.wait("document.querySelector('#chCmpBtn')")
    time.sleep(.5)
    assert phone.js("Math.round(document.querySelector('#drawer').getBoundingClientRect().left)") == 0
    phone.js("document.querySelector('#chCmpBtn').click();true")
    r = phone.js("(()=>{const p=document.querySelector('#chCmpPop').getBoundingClientRect();return [p.left,p.right,innerWidth]})()")
    assert r[0] >= 0 and r[1] <= r[2] and r[1] - r[0] > 250, r
    phone.js("document.querySelector('#sbw').remove();closeDetail();true")
