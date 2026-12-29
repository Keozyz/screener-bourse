"""Infobulle d'une couleur de graphique empilé : montant, part du total, détail de la colonne."""
import re

from jsengine import TPL, block, run

HELP = block("NF") + "".join(re.search(p, TPL).group(0) for p in ( r"const plain = .*?\n", r"const esc = .*?\n"))
JS = HELP + "const fmt=v=>(v/1e9).toFixed(1)+' Md$';" + block("STIP")
ITEMS = "[{n:'Dividendes',c:'#111',v:6e9},{n:'Rachats',c:'#222',v:14e9},{n:'Vide',c:'#333',v:null}]"


def test_hovered_colour_shows_amount_and_share_of_total():
    h = run(JS, f"segTip('2025',{ITEMS},1,20e9,'du total',fmt)")
    assert '<div class="h">Rachats · 2025</div>' in h
    assert "<b>14.0 Md$</b> · <b>70,0 %</b> du total" in h or "<b>14.0 Md$</b> · <b>70,0 %</b> du total" in h
    assert h.count('class="tr on"') == 1 and "Vide" not in h  # couleur absente ce jour-là : non listée
    assert "100\u202f%" in h  # ligne Total ; espace fine insécable avant %


def test_share_of_revenue_when_total_is_revenue():
    h = run(JS, f"segTip('2025',{ITEMS},0,60e9,'du chiffre d\\'affaires',fmt)")
    assert "10,0 %</b> du chiffre d" in h.replace(" ", " ")
    assert "Chiffre d'affaires" in h.replace("&#39;", "'") and not re.search(r"\b100\s%", h)


def test_no_share_without_total():
    h = run(JS, f"segTip('2025',{ITEMS},0,0,'du total',fmt)")
    assert "%" not in re.sub(r"\b100\s%", "", h) and "—" in h


def test_registry_ids():
    assert run(JS, "(TTR.length=0,[ttReg(()=>1),ttReg(()=>2),ttAttr(1,3)])") == [0, 1, ' data-tr="1" data-i="3" data-j="0"']
