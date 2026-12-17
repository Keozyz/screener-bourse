"""Bugs « Performance vs indice » :
- la performance 6 mois de l'indice n'était pas transmise au site (barre manquante) ;
- chaque ligne avait sa propre échelle, si bien que -7,8 % et -18,3 % avaient la même longueur."""
import re
from pathlib import Path

import update_data
from tests.jsengine import block, run, TPL  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent


def test_indice_transmet_la_perf_6_mois():
    assert "perf_6m" in update_data.MARKET_KEYS


def test_echelle_commune_aux_lignes():
    src = (ROOT / "template.html").read_text(encoding="utf-8")
    i = src.index("function hbarsCmp")
    fn = src[i:src.index("\nfunction ", i + 10)]
    js = ("var nul=v=>v===null||v===undefined||Number.isNaN(v);var esc=x=>String(x);var plain=x=>String(x);"
          + fn + ";var f=v=>String(v);var svg=hbarsCmp([['a',-0.078,-0.039,f],['b',-0.183,-0.06,f]],{a:'X',b:'Y'});")
    widths = run(js, "svg.match(/<rect[^>]*width=\"([0-9.]+)\"/g).map(s=>+s.match(/width=\"([0-9.]+)\"/)[1]).join(',')")
    w = [float(x) for x in str(widths).split(",")]
    # -18,3 % doit être nettement plus long que -7,8 %
    assert w[2] > w[0] * 2
