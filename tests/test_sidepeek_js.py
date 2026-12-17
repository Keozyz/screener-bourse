"""Fiche ouverte : le menu de gauche se masque (fiche en plein écran) et réapparaît au bord gauche."""
from pathlib import Path

TPL = (Path(__file__).resolve().parent.parent / "template.html").read_text(encoding="utf-8")


def test_classe_posee_et_retiree_avec_la_fiche():
    i = TPL.index("function openDetail")
    assert "document.body.classList.add('dopen')" in TPL[i:TPL.index("\nfunction ", i + 10)]
    j = TPL.index("function closeDetail")
    assert "classList.remove('dopen','sidepeek')" in TPL[j:TPL.index("\n", j)]


def test_zone_de_survol_et_regles_ordinateur_seulement():
    assert '<div id="sideHot"' in TPL
    css = TPL[TPL.index("<style>"):TPL.index("</style>")]
    k = css.index("body.dopen #side{")
    bloc = css[css.rindex("@media", 0, k):k]
    assert "min-width:901px" in bloc
    assert "body.dopen.sidepeek #side{transform:none" in css


def test_un_clic_dans_le_menu_ferme_la_fiche():
    m = TPL[TPL.index("/*SIDEPEEK>*/"):TPL.index("/*<SIDEPEEK*/")]
    assert "closeDetail()" in m and "mouseenter" in m and "mouseleave" in m
