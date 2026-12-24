# -*- coding: utf-8 -*-
"""Suivi de la note : performance ultérieure des quintiles de note fondamentale.

À partir des instantanés de data/history/ (la note telle qu'elle était publiée ce jour-là), on
classe les sociétés de chaque indice en 5 groupes égaux : Q1 = les 20 % de meilleures notes,
Q5 = les 20 % plus faibles. On mesure ensuite la performance moyenne (équipondérée) de chaque
groupe sur 1, 3 et 6 mois, à partir des cours ajustés des dividendes et des divisions déjà
téléchargés (rendement total, hors frais et impôts).

Limites (affichées sur le site) : historique court ; dates de départ qui se chevauchent ; seules
les sociétés encore dans l'indice aujourd'hui ont un cours (biais du survivant) ; aucune
significativité statistique ; ce n'est pas un backtest et cela ne prédit rien.
"""
import os
from datetime import date, timedelta

import snapshots as SN

HORIZONS = {"1m": 30, "3m": 91, "6m": 182}
MAX_GAP = 7          # jours sans cotation tolérés autour d'une date (week-ends, jours fériés)
MIN_COS = 25         # sociétés minimum par indice et par date de départ


def _d(x):
    return x if isinstance(x, date) else date.fromisoformat(str(x)[:10])


def snapshot_days(hist_dir):
    """[(jour, fichier)] : un instantané par jour (le dernier de la journée), du plus ancien au plus récent."""
    by_day = {}
    for day, hhmm, name in SN._list(hist_dir):
        by_day[day] = name  # _list est trié : le dernier de la journée l'emporte
    return sorted(by_day.items())


def weekly(days):
    """Au plus une date de départ par semaine ISO (la première), pour ne pas surpondérer les périodes
    où les instantanés sont quotidiens."""
    seen, out = set(), []
    for day, name in days:
        wk = _d(day).isocalendar()[:2]
        if wk not in seen:
            seen.add(wk)
            out.append((day, name))
    return out


def price_on(series, day):
    """Dernier cours à la date `day` ou avant (au plus MAX_GAP jours avant) ; None sinon."""
    if series is None or len(series) == 0:
        return None
    s = series.loc[:str(_d(day))]
    if len(s) == 0:
        return None
    last = s.index[-1]
    last = last.date() if hasattr(last, "date") else _d(last)
    if (_d(day) - last).days > MAX_GAP:
        return None
    v = float(s.iloc[-1])
    return v if v > 0 else None


def quintile_returns(rows, closes, index, d0, d1, index_of=None):
    """Rendements moyens Q1..Q5 (Q1 = meilleures notes) entre d0 et d1 pour un indice, ou None."""
    obs = []
    for cid, r in rows.items():
        if (r.get("index") or (index_of or {}).get(cid)) != index or r.get("score") is None:
            continue
        p0, p1 = price_on(closes.get(cid), d0), price_on(closes.get(cid), d1)
        if p0 and p1:
            obs.append((-float(r["score"]), cid, p1 / p0 - 1))
    if len(obs) < MIN_COS:
        return None
    obs.sort()
    n = len(obs)
    q = []
    for k in range(5):
        grp = obs[k * n // 5:(k + 1) * n // 5]
        q.append(sum(x[2] for x in grp) / len(grp))
    return {"q": q, "all": sum(x[2] for x in obs) / n, "n": n}


def compute(snaps, closes, last_day, indices=("SP500", "STOXX600"), horizons=HORIZONS, index_of=None):
    """snaps : [(jour, {id: {score, index, …}})] ; closes : {id: Series de cours ajustés indexée par date}.
    Renvoie le résumé publié dans DATA.score_perf."""
    last_day = _d(last_day)
    out = {"first": snaps[0][0] if snaps else None, "n_snaps": len(snaps), "last_price_day": str(last_day),
           "horizons": {}}
    for h, days in horizons.items():
        res = {"days": days, "n_starts": 0, "from": None, "to": None, "next": None}
        starts = [(d, rows) for d, rows in snaps if _d(d) + timedelta(days=days) <= last_day]
        if not starts:
            res["next"] = str(_d(snaps[0][0]) + timedelta(days=days)) if snaps else None
        for ix in indices:
            per = []
            for d, rows in starts:
                r = quintile_returns(rows, closes, ix, _d(d), _d(d) + timedelta(days=days), index_of)
                if r:
                    per.append((d, r))
            if not per:
                continue
            k = len(per)
            res[ix] = {"n_starts": k,
                       "q": [round(sum(r["q"][i] for _, r in per) / k, 4) for i in range(5)],
                       "all": round(sum(r["all"] for _, r in per) / k, 4),
                       "n": round(sum(r["n"] for _, r in per) / k),
                       "q1_beats_q5": sum(1 for _, r in per if r["q"][0] > r["q"][4])}
            res["n_starts"] = max(res["n_starts"], k)
            res["from"] = min(res["from"] or per[0][0], per[0][0])
            res["to"] = max(res["to"] or per[-1][0], per[-1][0])
        out["horizons"][h] = res
    return out


def from_history(hist_dir, hist, last_day, index_of=None):
    """Charge les instantanés utiles (au moins 30 jours avant la dernière cotation) et calcule le suivi.
    hist : {symbole: DataFrame avec colonne Close (« Adj Close » si présent : dividendes compris)}."""
    days = weekly(snapshot_days(hist_dir))
    if not days:
        return compute([], {}, last_day)
    min_h = min(HORIZONS.values())
    useful = [(d, n) for d, n in days if _d(d) + timedelta(days=min_h) <= _d(last_day)]
    snaps = [(d, SN.load(os.path.join(hist_dir, n))[1]) for d, n in useful]
    closes = {s: df["Adj Close" if "Adj Close" in df else "Close"].dropna() for s, df in hist.items() if df is not None and "Close" in df}
    res = compute(snaps, closes, last_day, index_of=index_of)
    res["first"], res["n_snaps"] = days[0][0], len(days)  # y compris les instantanés trop récents
    for h, r in res["horizons"].items():
        if not r["n_starts"]:
            r["next"] = str(_d(days[0][0]) + timedelta(days=r["days"]))
    return res
