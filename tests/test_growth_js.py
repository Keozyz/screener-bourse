"""Phase 2 côté page : croissances moyennes (D2, D3), n.d. au lieu de NaN / Infinity (D1), pluriels, onglet (D8)."""
import re

from jsengine import TPL, block, run

NUL = re.search(r"const nul = .*?;.*?\n", TPL).group(0)
PLUR = re.search(r"const plur = .*?;.*?\n", TPL).group(0)
JS = NUL + PLUR + block("GROWTH")


def g(vals, labels, start=0):
    return run(JS, f"(r=>r&&Math.round(r.g*1e4)/1e4)(gcagr({vals},{labels},{start}))")


def test_nul_treats_infinity_and_nan_as_missing():
    assert run(NUL, "[nul(Infinity),nul(-Infinity),nul(NaN),nul(null),nul(0),nul('x')]") == [True, True, True, True, False, False]


def test_no_cagr_across_missing_years():
    assert g("[1,2,3,9]", "[2021,2022,2023,2026]") is None  # ZEG.L
    assert g("[100,110,121]", "[2021,2022,2023]") == 0.1
    assert g("[100,110,121]", "['2021','2022','2023']") == 0.1  # libellés texte (série de la fiche)


def test_cagr_since_break():
    # 3M : rupture 2022, croissance de 2022 à 2025 seulement
    v, y = "[30.3,32.2,35.4,26.2,24.6,24.6,24.9]", "[2019,2020,2021,2022,2023,2024,2025]"
    s = run(JS, f"histStart({y},{{breaks:[2022]}})")
    assert s == 3
    assert g(v, y, s) == round((24.9 / 26.2) ** (1 / 3) - 1, 4)
    assert run(JS, f"histStart([2021,2022,2023,2026],{{gaps:[[2023,2026]]}})") == 3


def test_cagr_rejects_non_positive_and_single_point():
    assert g("[-5,10]", "[2022,2023]") is None
    assert g("[null,10]", "[2022,2023]") is None


def test_plural():
    assert run(PLUR, "[plur(0,'an'),plur(1,'an'),plur(1.5,'an'),plur(2,'an'),plur(1,'exercice'),plur(3,'société')]") == \
        ["an", "an", "an", "ans", "exercice", "sociétés"]


def test_no_hardcoded_plural_after_count():
    assert "length} ans" not in TPL and "${nn} exercices" not in TPL and "${mem.length} sociétés" not in TPL


def test_history_tab_label():
    # onglets Croissance et Historique fusionnés (pas de doublon)
    assert "['hist','Historique & croissance']" in TPL and "Historique 10 ans" not in TPL
    assert "['growth'," not in TPL


def test_notes_for_breaks_gaps_negative_revenue_and_finance_ev():
    for frag in ("Rupture de périmètre", "manquant", "Chiffre d'affaires négatif publié", "Valeur d'entreprise et multiples VE non calculés"):
        assert frag in TPL, frag
