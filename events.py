# -*- coding: utf-8 -*-
"""Publications de résultats, réaction du cours et dividendes (lot 3).

Sources :
- dates et heures des résultats aux États-Unis : dépôts officiels à la SEC (formulaire 8-K, rubrique 2.02),
  accès automatisé autorisé (10 requêtes par seconde au plus, voir segments.get) ;
- quelques sociétés européennes : dates reprises des communiqués officiels (publications_eu.json, un lien par date) ;
- cours et dividendes : séries déjà téléchargées par update_data.py (aucune requête de plus).

Jamais de valeur inventée : un cours, une heure ou un exercice manquant donne None.

    python events.py            -> data/events.json (dates SEC)
"""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

from dateutil.tz import gettz

import segments as S
import sources as SRC

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = "data/events.json"
EU_FILE = os.path.join(ROOT, "publications_eu.json")
NY = gettz("America/New_York")
N = 8            # publications affichées
KEEP_DAYS = 3 * 366


# ---------------------------------------------------------------- dates SEC
def session_of(accepted, report_date):
    """Heure de dépôt (UTC) et date de l'événement -> (date, "HH:MM", séance).
    séance : "av" avant l'ouverture, "se" pendant, "ap" après la clôture, None si le dépôt ne suit pas
    l'événement le jour même (l'heure réelle du communiqué est alors inconnue)."""
    t = datetime.fromisoformat(accepted[:19]).replace(tzinfo=timezone.utc).astimezone(NY)
    d = t.date().isoformat()
    if report_date and report_date != d:
        return report_date, None, None
    m = t.hour * 60 + t.minute
    return d, t.strftime("%H:%M"), "av" if m < 570 else "se" if m < 960 else "ap"


def from_filings(rows, today):
    """Dépôts [{form, filed, accepted, report, items, acc}] -> publications, la plus récente d'abord, une par trimestre.
    S'il y a plusieurs 8-K 2.02 pour un trimestre (chiffres préliminaires), on garde le dernier avant le 10-Q / 10-K."""
    periodic = sorted((r["filed"], r["report"]) for r in rows if r["form"] in ("10-Q", "10-K") and r["report"])
    best = {}
    for r in sorted((r for r in rows if r["form"] == "8-K" and "2.02" in (r["items"] or "").split(",")), key=lambda r: r["accepted"]):
        f = date.fromisoformat(r["filed"])
        if (today - f).days > KEEP_DAYS:
            continue
        per = next((rd for ff, rd in periodic if 0 <= (date.fromisoformat(ff) - f).days <= 75 and rd < r["filed"]), None)
        key = per or "dépôt " + r["filed"]
        if per is None and (today - f).days > 75:
            continue  # ni 10-Q ni 10-K dans les 75 jours : ce n'est pas une publication trimestrielle
        d, h, s = session_of(r["accepted"], r["report"])
        best[key] = {"d": d, "h": h, "s": s, "per": per, "src": "sec", "acc": r["acc"]}
    return sorted(best.values(), key=lambda e: e["d"], reverse=True)[:N]


def _rows(x):
    n = len(x["form"])
    col = lambda k: x.get(k) or [""] * n
    return [dict(form=a, filed=b, accepted=c, report=d, items=e, acc=g) for a, b, c, d, e, g in
            zip(col("form"), col("filingDate"), col("acceptanceDateTime"), col("reportDate"), col("items"), col("accessionNumber"))]


def sec_company(cik, today):
    r = S.get(f"https://data.sec.gov/submissions/CIK{cik}.json")
    if not r:
        return None
    fl = r.json()["filings"]
    rows = _rows(fl["recent"])
    since = (today - timedelta(days=KEEP_DAYS)).isoformat()
    for f in (fl.get("files") or [])[:4]:  # banques : des milliers de dépôts par an, la suite est dans d'autres fichiers
        if min((x["filed"] for x in rows), default="") <= since or len(from_filings(rows, today)) >= N:
            break
        more = S.get("https://data.sec.gov/submissions/" + f["name"])
        if not more:
            break
        rows += _rows(more.json())
    return from_filings(rows, today)


def ciks_of(ciks, t):
    t = t.upper()
    return ciks.get(t) or ciks.get(t.replace("-", ".")) or ciks.get(t.replace(".", "-"))


def collect():
    today = date.today()
    prev = load(OUT).get("items", {})
    r = S.get("https://www.sec.gov/files/company_tickers.json")
    if not r:
        S.log("Dates de résultats : SEC injoignable, dates précédentes conservées")
        return
    ciks = {v["ticker"].upper(): str(v["cik_str"]).zfill(10) for v in r.json().values()}
    ids = [c["id"] for c in load("data/screener.json").get("companies", []) if c.get("index") == "SP500"]
    S.log(f"Dates de résultats (SEC, 8-K 2.02) : {len(ids)} sociétés…")

    def one(t):
        cik = ciks_of(ciks, t)
        try:
            return t, (sec_company(cik, today) if cik else None)
        except Exception as e:
            S.log(t, "erreur", e)
            return t, None

    res, got = {}, 0  # got : dates lues maintenant, sans compter celles reprises de la veille
    with ThreadPoolExecutor(6) as ex:
        for t, e in ex.map(one, ids):
            got += bool(e)
            e = [dict(x, cik=int(ciks_of(ciks, t))) for x in e] if e else prev.get(t)
            if e:
                res[t] = e
    os.makedirs("data", exist_ok=True)
    tmp = OUT + ".tmp"
    with open(tmp, "w") as f:
        json.dump({"updated": time.time(), "items": res}, f, separators=(",", ":"))
    os.replace(tmp, OUT)
    SRC.mark("events", got, S.NET)
    S.log(f"  {len(res)} sociétés, {sum(len(v) >= N for v in res.values())} avec {N} publications")


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def all_events():
    """Dates SEC + dates européennes relevées sur les communiqués officiels."""
    out = dict(load(os.path.join(ROOT, OUT)).get("items", {}))
    for k, v in load(EU_FILE).items():
        if not k.startswith("_"):
            out[k] = sorted((dict(e, src="off") for e in v), key=lambda e: e["d"], reverse=True)[:N]
    for k, v in load(os.path.join(ROOT, LOG)).items():
        if k not in out:
            out[k] = [{"d": d, "src": "cal"} for d in sorted(v, reverse=True)[:N]]
    return out


# ---------------------------------------------------------------- réaction du cours
def reaction(dates, px, idx, d, s):
    """dates : séances du titre (AAAA-MM-JJ, croissantes), px : clôtures, idx : {date: clôture de l'indice}.
    Base = dernière clôture avant l'annonce. J = première séance qui réagit (la suivante si annonce après la clôture ;
    "jm" : annoncé le jour même avant ou pendant la séance).
    -> {"j": date de J, "pre": [brut, anormal], "r0", "r1", "r2", "r5"} ; None si l'heure est inconnue ou la base absente.
    pre : de la clôture de J-5 à celle de J-1. Rendement anormal = titre − indice, entre les mêmes dates."""
    if s is None or not dates:
        return None
    j = next((i for i, x in enumerate(dates) if (x > d if s == "ap" else x >= d)), None)
    if j is None or j < 1 or (date.fromisoformat(dates[j]) - date.fromisoformat(d)).days > 5:
        return None  # pas encore de séance, ou cotation suspendue : aucune réaction mesurable

    def ret(a, b):
        if a < 0 or b >= len(dates) or not px[a] or not px[b]:
            return None
        r = px[b] / px[a] - 1
        ia, ib = idx.get(dates[a]), idx.get(dates[b])
        return [round(r, 5), round(r - (ib / ia - 1), 5) if ia and ib else None]

    out = {"j": dates[j], "pre": ret(j - 5, j - 1)}
    for k in (0, 1, 2, 5):
        out["r%d" % k] = ret(j - 1, j + k)
    return out if out["r0"] else None


def closes(df):
    if df is None or "Close" not in df:
        return [], []
    c = df["Close"].dropna()
    return [x.strftime("%Y-%m-%d") for x in c.index], [float(v) for v in c]


def quarter(Q, per):
    """CA et BPA publiés du trimestre clos à `per`, et leur croissance sur un an (même trimestre, 12 mois avant)."""
    ends = (Q or {}).get("end") or []
    if not per:
        return {}
    near = lambda t, tol: next((i for i, e in enumerate(ends) if e and abs((date.fromisoformat(e) - t).days) <= tol), None)
    t = date.fromisoformat(per)
    i, p = near(t, 6), near(t - timedelta(days=365), 12)
    if i is None:
        return {}
    out = {}
    for k in ("rev", "eps"):
        v = (Q.get(k) or [None] * len(ends))[i]
        b = (Q.get(k) or [None] * len(ends))[p] if p is not None else None
        out[k] = v
        out[k + "_g"] = round(v / b - 1, 5) if v is not None and b is not None and b > 0 else None  # base nulle ou négative : sans signification
    return out


def build(rows, hist, accounts, bench_of):
    """Ajoute à chaque ligne `res` (publications, la plus récente d'abord)."""
    ev = all_events()
    ix = {}
    n = 0
    for r in rows:
        L = ev.get(r["id"])
        if not L:
            continue
        b = bench_of(r)
        if b not in ix:
            ix[b] = dict(zip(*closes(hist.get(b))))
        dts, px = closes(hist.get(r["id"]))
        Q = (accounts.get(r["id"]) or {}).get("Q")
        old = {e["d"]: e for e in r.get("res") or []}
        out = []
        for e in L:
            x = {k: e[k] for k in ("d", "h", "s", "per", "src", "url", "lab") if e.get(k) is not None}
            if e.get("cik") and e.get("acc"):
                x["url"] = f"https://www.sec.gov/Archives/edgar/data/{e['cik']}/{e['acc'].replace('-', '')}/{e['acc']}-index.htm"
            x["r"] = reaction(dts, px, ix[b], e["d"], e.get("s")) or (old.get(e["d"]) or {}).get("r")
            x.update({k: v for k, v in quarter(Q, e.get("per")).items() if v is not None})
            out.append(x)
        r["res"] = out
        r["rl"] = [out[0]["d"], out[0].get("s")] if out else None  # dernière publication, pour le calendrier
        n += 1
    return n


# ---------------------------------------------------------------- dividendes
def months(df):
    """Cours mensuels avec dividendes -> ({"AAAA-MM": montant}, premier mois coté)."""
    if df is None or "Dividends" not in df or not len(df):
        return None, None
    s = df["Dividends"].fillna(0)
    return {d.strftime("%Y-%m"): round(float(v), 5) for d, v in s.items() if v > 0}, df.index[0].strftime("%Y-%m")


def recent(df):
    """Cours quotidiens avec dividendes -> [[date de détachement, montant]], le plus récent d'abord (2 ans)."""
    if df is None or "Dividends" not in df:
        return []
    s = df["Dividends"].fillna(0)
    return [[d.strftime("%Y-%m-%d"), round(float(v), 5)] for d, v in s[s > 0].items()][::-1]


def splits(df, sym=""):
    """Cours -> [[date, rapport]] des divisions d'actions de la période, la plus ancienne d'abord.
    Yahoo y mêle les scissions (FedEx 1,241) : le cours est ajusté mais le nombre d'actions ne change pas. Elles sont écartées :
    une division a un rapport simple (2, 3, 1,5…) ou son inverse (regroupement). Hors États-Unis (symbole avec suffixe), les
    attributions gratuites (Air Liquide : 1 pour 10, soit 1,1) comptent aussi : le nombre d'actions détenues change."""
    if df is None or "Stock Splits" not in df:
        return []
    s = df["Stock Splits"].fillna(0)
    simple = lambda v: any(abs(x * 2 - round(x * 2)) < 0.002 and x > 1.4 for x in (v, 1 / v)) or \
        ("." in sym and v > 1 and abs(1 / (v - 1) - round(1 / (v - 1))) < 0.001 and round(1 / (v - 1)) <= 20)
    return [[d.strftime("%Y-%m-%d"), round(float(v), 6)] for d, v in s[s > 0].items() if simple(v)]


def split_factor(spl, after, until="9999"):
    """Nombre d'actions d'aujourd'hui pour une action détenue à la date « after » (divisions entre les deux dates)."""
    k = 1.0
    for d, v in spl or []:
        if after < d <= until:
            k *= v
    return k


FREQ = {1: "annuel", 2: "semestriel", 4: "trimestriel", 12: "mensuel"}


def dividends(by_month, first, year, rec=None):
    """Dividendes par année civile complète -> {y, v, freq, cagr, cagr_n, up, odd}.
    - l'année en cours et la première année cotée (incomplète) sont exclues ;
    - cagr : seulement si toutes les années de la période ont un dividende, sans versement inhabituel ;
    - up : années consécutives de hausse, None si un versement inhabituel fausse la série."""
    if by_month is None or first is None:
        return None
    y0 = int(first[:4]) + (0 if first[5:] == "01" else 1)
    ys = list(range(max(y0, year - 10), year))
    if not ys or not any(int(m[:4]) >= ys[0] for m in by_month):
        return None
    pay = {y: [v for m, v in sorted(by_month.items()) if int(m[:4]) == y] for y in ys}
    v = [round(sum(pay[y]), 5) if pay[y] else None for y in ys]
    cnt = [len(pay[y]) for y in ys]
    last = [c for c in cnt[-3:]]
    freq = FREQ.get(last[-1]) if len(last) >= 2 and last[-1] == last[-2] else None
    if rec and not freq and len({c for c in last if c}) == 1:
        freq = FREQ.get(next(c for c in last if c))
    # versement inhabituel : nombre de versements qui change d'une année à l'autre, ou montant > 3 fois la médiane de l'année
    odd = []
    mode = max(set(c for c in cnt if c), key=cnt.count) if any(cnt) else 0
    for i, y in enumerate(ys):
        p = sorted(pay[y])
        if p and (len(p) != mode or (len(p) >= 3 and p[-1] > 3 * p[len(p) // 2])):
            odd.append(y)
    out = {"y": ys, "v": v, "freq": freq, "odd": odd, "cagr": None, "cagr_n": None, "up": None}
    # période la plus longue, jusqu'à la dernière année, sans année manquante ni versement inhabituel
    k = len(ys)
    while k > 0 and v[k - 1] is not None and ys[k - 1] not in odd:
        k -= 1
    run = v[k:]
    if len(run) >= 4:
        out["cagr"], out["cagr_n"] = round((run[-1] / run[0]) ** (1 / (len(run) - 1)) - 1, 5), len(run) - 1
    if len(run) >= 2:
        u = 0
        for a, b in zip(run[::-1][1:], run[::-1]):
            if b <= a * 1.0005:
                break
            u += 1
        # série interrompue par la limite des données et non par une baisse : c'est un minimum
        out["up"], out["up_min"] = u, u == len(run) - 1
    return out


def info_dates(info, today, recent_div):
    """Prochain détachement annoncé (date future seulement) et paiement s'il s'y rapporte ; prochains résultats :
    date estimée ou confirmée, et séance pour les sociétés américaines (heures peu fiables en Europe)."""
    def day(k):
        v = info.get(k)
        try:
            return datetime.fromtimestamp(float(v), timezone.utc).date() if v else None
        except (TypeError, ValueError, OverflowError, OSError):
            return None
    ex, pay = day("exDividendDate"), day("dividendDate")
    out = {"ex_div": None, "pay_div": None, "ne_s": None}
    if ex and ex >= today:
        out["ex_div"] = ex.isoformat()
    ref = ex or (date.fromisoformat(recent_div[0][0]) if recent_div else None)
    if pay and pay >= today and ref and 0 <= (pay - ref).days <= 120:
        out["pay_div"] = pay.isoformat()
    out["ne_est"] = True if info.get("isEarningsDateEstimate") else None
    ts = info.get("earningsTimestampStart")
    if ts and not out["ne_est"] and str(info.get("exchangeTimezoneName", "")) == "America/New_York":
        t = datetime.fromtimestamp(float(ts), timezone.utc).astimezone(NY)
        m = t.hour * 60 + t.minute
        if t.date() >= today and m:
            out["ne_s"] = "av" if m < 570 else "ap" if m >= 960 else None
    return out


def refresh_dividends(rows, hist, today):
    """Derniers versements (2 ans de cours quotidiens) et détachements passés retirés."""
    for r in rows:
        df = hist.get(r["id"])
        L = recent(df)
        if df is not None and "Dividends" in df:
            r["dvr"] = L[:12]
            r["div_last"] = L[0][1] if L else None
        for k in ("ex_div", "pay_div"):
            if r.get(k) and r[k] < today.isoformat():
                r[k] = None
        r["div_freq"] = (r.get("dvh") or {}).get("freq")


LOG = "data/earn_log.json"


def log_passed(prev, today):
    """Archive les dates annoncées une fois passées (sociétés sans autre source de dates, surtout en Europe).
    Seulement les dates confirmées par la société ; l'heure n'est pas connue, donc aucune réaction n'en est déduite."""
    lg = load(LOG)
    ch = False
    for i, r in prev.items():
        d = r.get("next_earnings")
        if d and d < today.isoformat() and not r.get("ne_est") and "ne_est" in r and d not in lg.get(i, []):
            lg.setdefault(i, []).append(d)
            ch = True
    if ch:
        with open(LOG, "w") as f:
            json.dump(lg, f, separators=(",", ":"))


if __name__ == "__main__":
    sys.exit(collect())
