"""Style « outil d'analyse » : pas de petites majuscules espacées, coins quasi carrés, pas d'ombres décoratives."""
import re
from pathlib import Path

TPL = (Path(__file__).resolve().parent.parent / "template.html").read_text(encoding="utf-8")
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


def test_vert_et_rouge_de_bourse_vifs():
    # hausse / baisse : vert et rouge vifs, en clair comme en sombre
    for v in ("--good:#16a34a", "--critical:#dc2626", "--div-pos:#16a34a", "--div-neg:#dc2626",
              "--div-pos:#22c55e", "--div-neg:#ef4444"):
        assert v in CSS


def test_pas_de_lecture_dans_les_indicateurs_ni_ca_trimestriel_en_kpi():
    i = TPL.index("function indRow")
    assert "Lecture" not in TPL[i:TPL.index("\n}", i)]
    j = TPL.index("  sk:c=>{")
    assert "qBars(c)" not in TPL[j:TPL.index("\n  profile:", j)]
