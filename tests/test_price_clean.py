"""Bug ROSE.L : cours publiés en livres au lieu de pence pendant quelques séances (÷100),
d'où une volatilité de 9 900 % et un bêta de 38."""
import numpy as np
import pandas as pd

from price_clean import clean_history, drop_one_day_spikes, fix_unit_jumps


def _df(closes):
    idx = pd.bdate_range("2025-01-01", periods=len(closes))
    c = pd.Series(closes, index=idx, dtype=float)
    return pd.DataFrame({"Open": c, "High": c * 1.01, "Low": c * 0.99, "Close": c, "Volume": 1000})


def test_periode_en_livres_remise_en_pence():
    closes = [720.0] * 10 + [7.20] * 5 + [720.0] * 10 + [715.0]
    out = fix_unit_jumps(_df(closes))
    assert out["Close"].min() > 700
    assert out["High"].iloc[12] > 700
    assert abs(out["Close"].pct_change().dropna()).max() < 0.01


def test_unite_la_plus_frequente_conservee_meme_si_la_derniere_seance_est_fausse():
    closes = [500.0] * 20 + [5.0]
    out = fix_unit_jumps(_df(closes))
    assert out["Close"].iloc[-1] == 500.0


def test_vraie_chute_non_modifiee():
    closes = [100.0] * 10 + [60.0] * 10
    out = clean_history(_df(closes))
    assert list(out["Close"]) == closes


def test_seance_isolee_aberrante_retiree():
    closes = [610.0] * 5 + [284.0] + [610.0] * 5
    out = drop_one_day_spikes(_df(closes))
    assert len(out) == 10 and out["Close"].min() == 610.0


def test_volatilite_raisonnable_apres_nettoyage():
    rng = np.random.default_rng(0)
    base = 700 * np.cumprod(1 + rng.normal(0, 0.01, 300))
    glitch = base.copy()
    glitch[100:104] /= 100
    v = clean_history(_df(list(glitch)))["Close"].pct_change().std() * np.sqrt(252)
    assert v < 0.3
