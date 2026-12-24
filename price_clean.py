"""Nettoyage des séries de cours Yahoo.

Bug constaté sur des titres de Londres (ex. Rosebank, ROSE.L) : pendant quelques séances, Yahoo
publie les cours en livres au lieu de pence (division par 100), puis revient aux pence. Les
indicateurs voyaient alors une « chute » de -99 % suivie d'un « bond » de +9 900 %
(volatilité affichée : 9 900 %, bêta : 38).

- fix_unit_jumps : une variation d'un facteur 100 exactement (à 5 % près) entre deux séances n'est
  pas un mouvement de marché ; les séances concernées sont remises à l'échelle du dernier cours.
- drop_one_day_spikes : une séance isolée qui s'écarte de plus de 40 % alors que la veille et le
  lendemain sont identiques (à 3 % près) est une erreur de cotation ; elle est retirée (pas remplacée).
Aucune valeur n'est inventée : les cours sont soit remis à l'échelle (même cours, autre unité),
soit retirés.
"""
import numpy as np
import pandas as pd

PRICE_COLS = ("Open", "High", "Low", "Close", "Adj Close")
UNIT = 100.0
TOL = 0.05


def fix_unit_jumps(df):
    if df is None or "Close" not in df or len(df) < 2:
        return df
    c = df["Close"].astype(float)
    ratio = (c / c.shift(1)).to_numpy()
    factor = np.ones(len(c))
    f = 1.0
    for i in range(1, len(c)):
        r = ratio[i]
        if np.isfinite(r) and r > 0:
            if abs(r * UNIT - 1) < TOL:        # cours soudain 100 fois plus petit
                f *= UNIT
            elif abs(r / UNIT - 1) < TOL:      # cours soudain 100 fois plus grand
                f /= UNIT
        factor[i] = f
    # on garde l'unité la plus fréquente sur la période (les erreurs ne durent que quelques séances)
    vals, counts = np.unique(np.round(np.log10(factor)).astype(int), return_counts=True)
    factor = factor / 10.0 ** vals[np.argmax(counts)]
    if np.allclose(factor, 1.0):
        return df
    out = df.copy()
    for k in PRICE_COLS:
        if k in out:
            out[k] = out[k].astype(float) * factor
    return out


def drop_one_day_spikes(df, jump=0.40, back=0.03):
    if df is None or "Close" not in df or len(df) < 3:
        return df
    c = df["Close"].astype(float)
    prev, nxt = c.shift(1), c.shift(-1)
    spike = ((c / prev - 1).abs() > jump) & ((nxt / prev - 1).abs() < back)
    if not spike.any():
        return df
    return df.loc[~spike.fillna(False)]


def clean_history(df):
    if df is None or not isinstance(df, pd.DataFrame) or "Close" not in df:
        return df
    df = df.dropna(subset=["Close"])
    return drop_one_day_spikes(fix_unit_jumps(df))
