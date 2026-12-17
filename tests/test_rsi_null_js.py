"""Bug : une société sans RSI (valeur vide) apparaissait parmi les « survendues (RSI < 30) »,
car en JavaScript null < 30 vaut vrai. Idem pour la compression Bollinger."""
import re
from pathlib import Path

TPL = (Path(__file__).resolve().parent.parent / "template.html").read_text(encoding="utf-8")


def test_aucune_comparaison_inferieur_sans_garde_sur_rsi_ou_bollinger():
    for champ in ("rsi", "bb_squeeze"):
        for m in re.finditer(r"c\.%s<" % champ, TPL):
            avant = TPL[max(0, m.start() - 40):m.start()]
            assert "!nul(c.%s)&&" % champ in avant, avant + TPL[m.start():m.start() + 20]

