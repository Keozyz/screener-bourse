"""Bugs d'interface : couronnes nordiques toutes affichées « kr » (NOK, SEK, DKK confondues) ;
liste filtrée sans résultat : tableau vide sans explication."""
import site_build as SB
from pathlib import Path

TPL = SB.template()


def test_couronnes_distinguees():
    i = TPL.index("const curSym")
    seg = TPL[i:TPL.index("\n", TPL.index("\n", i) + 1)]
    assert "SEK:'SEK'" in seg and "DKK:'DKK'" in seg and "NOK:'NOK'" in seg and "'kr'" not in seg


def test_message_liste_vide():
    i = TPL.index("function renderTable")
    assert "Aucune société ne correspond à ces critères" in TPL[i:TPL.index("\nfunction ", i + 10)]
