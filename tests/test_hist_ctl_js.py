"""Réglages par graphique de l'onglet Historique : période et horizon propres à chaque graphique."""
import re

from jsengine import TPL, block, run

PICK = re.search(r"const pick=.*?\n", TPL).group(0)
JS = PICK + "const HSPANS=[5,10,20];" + block("HCTL")


def test_saved_settings_are_validated():
    r = run(JS, """hvLoad('{"rev":{"p":"Q","s":20},"ni":{"p":"X","s":7},"__proto__":{"p":"Q"}}')""")
    assert r["rev"] == {"p": "Q", "s": 20}
    assert r["ni"] == {"p": "A", "s": 10}  # valeurs inconnues : défaut
    assert run(JS, "Object.keys(hvLoad('pas du json'))") == []


def test_each_chart_keeps_its_own_setting():
    r = run(JS, "(hv=>[hvGet(hv,'rev'),hvGet(hv,'ni')])({rev:{p:'Q',s:5}})")
    assert r == [{"p": "Q", "s": 5}, {"p": "A", "s": 10}]


def test_annual_only_charts_cannot_switch_to_quarters():
    assert run(JS, "hvGet({roe:{p:'Q',s:20}},'roe')") == {"p": "A", "s": 20}
    html = run(JS, "hCtl('bil',{p:'A',s:10},40)")
    assert re.search(r'data-hper="Q" class="" disabled title="Donnée annuelle uniquement"', html)


def test_controls_layout_period_left_horizon_right():
    html = run(JS, "hCtl('rev',{p:'A',s:10},2)")
    assert html.index('aria-label="Période"') < html.index('aria-label="Horizon"')
    assert 'data-hspan="10" class="on"' in html
    assert "Comptes trimestriels non disponibles" in html  # moins de 4 trimestres
