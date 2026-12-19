"""Contrôles de recette chiffrés sur data/screener.json (bug bounty du 16/12/2026).

Usage : python recette.py [chemin du JSON]   -> imprime les contrôles 2, 3, 4, 5, 6 et 14.
Le contrôle 6 exécute la fonction reweight() de template.html (JavaScriptCore / node) sur toutes les sociétés.
"""
import json
import os
import sys
from collections import Counter
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests"))

FIN = {"Finance"}
TICKERS = ["SNDK", "MU", "EOG", "DVA", "MCD"]


def by_id(C, t):
    return next((c for c in C if c["id"] == t), {})


def main(path="data/screener.json"):
    d = json.load(open(path))
    C = d["companies"]
    today = date.today().isoformat()
    print(f"Données générées le {d.get('generated')} · version {d.get('data_version')} · {len(C)} sociétés")

    print("\n2. Sociétés par last_date et par indice")
    for ix in d.get("indices") or ("SP500", "STOXX600"):
        cnt = Counter(c.get("last_date") for c in C if ix in (c.get("ix") or [c.get("index")]))
        print(f"   {ix}: " + ", ".join(f"{k}: {v}" for k, v in sorted(cnt.items(), key=lambda x: str(x[0]), reverse=True)[:4]))
    fr = d.get("freshness") or {}
    print(f"   Retards signalés (freshness) : {json.dumps({k: v for k, v in fr.items() if k != 'by_index'}, ensure_ascii=False)[:300]}")

    print("\n3. Contrôles de valeurs")
    past = [c["id"] for c in C if c.get("next_earnings") and str(c["next_earnings"])[:10] < today]
    pb = [c["id"] for c in C if c.get("pb") is not None and c["pb"] < 0]
    roe = [c["id"] for c in C if c.get("roe") is not None and abs(c["roe"]) > 2]
    ev = [c["id"] for c in C if c.get("sector") in FIN and c.get("ev") is not None and c["ev"] < 0]
    print(f"   next_earnings passées : {len(past)} {past[:5]}")
    print(f"   P/B < 0 : {len(pb)} {pb[:5]}")
    print(f"   |ROE| > 200 % : {len(roe)} {roe[:5]}")
    print(f"   VE < 0 chez les financières : {len(ev)} {ev[:5]}  (corrigé en phase 2, D5)")

    print("\n   Phase 2 (données)")
    de = {"Deutschland", "Schweiz", "Australien", "Bermudas", "China", "Singapur", "Chile", "Brasilien", "Jordanien",
          "Georgien", "Vereinigte Staaten von Amerika"}
    print(f"   pays encore en allemand : {sum(c.get('country') in de for c in C)}")
    tk = Counter(c.get("ticker") for c in C)
    print(f"   tickers en double : {sum(1 for v in tk.values() if v > 1)} · MRK -> {[c['ticker'] for c in C if c['id'] in ('MRK', 'MRK.DE')]}")
    print(f"   VE ou multiples VE renseignés chez les financières : "
          f"{sum(1 for c in C if c.get('sector') in FIN and any(c.get(k) is not None for k in ('ev', 'ev_ebitda', 'ev_sales', 'ev_fcf')))}")
    print(f"   CA nul ou négatif dans le tableau : {sum(1 for c in C if c.get('revenue') is not None and c['revenue'] <= 0)} · "
          f"CA négatif signalé (rev_neg) : {sum(1 for c in C if c.get('rev_neg'))} · croissance du CA chez eux : "
          f"{sum(1 for c in C if c.get('rev_neg') and c.get('rev_growth') is not None)}")
    print(f"   ruptures de périmètre (break_year) : {sum(1 for c in C if c.get('break_year'))} · GE {by_id(C, 'GE').get('break_year')} · MMM {by_id(C, 'MMM').get('break_year')}")

    print("\n4. Notes et rangs")
    by = {c["id"]: c for c in C}
    for t in TICKERS:
        c = by.get(t) or {}
        print(f"   {t:5} note {c.get('score')} · rang {c.get('rank')} · brut {c.get('score_raw')} · cyclique {c.get('cyclical')}")
    print(f"   Pondérations publiées : {d.get('weights')}")

    print("\n5. Tendance technique")
    sig = Counter(c.get("signal") for c in C)
    print("   " + ", ".join(f"{k}: {v}" for k, v in sig.most_common()))
    mom = [c for c in C if c.get("signal") == "Très positive" and (c.get("rs_6m") or 0) > 0]
    print(f"   Sélection Momentum : {len(mom)} (S&P {sum(c['index'] == 'SP500' for c in mom)}, STOXX {sum(c['index'] == 'STOXX600' for c in mom)})")

    print("\n6. reweight(ALL, W0) contre les notes publiées")
    try:
        from jsengine import block, run
        cols = ["id", "index", "ix", "s_ix", "sector", "s_valuation", "s_growth", "s_profitability", "s_health", "s_dividend", "s_technical"]
        recs = [{k: c.get(k) for k in cols} for c in C]
        w = {k: round(v * 100) for k, v in (d.get("weights") or {}).items()}  # comme W0 dans la page
        w.setdefault("technical", 0)
        res = run(block("REWEIGHT") + f"\nconst __r=reweight({json.dumps(recs)},{json.dumps(w)});",
                  "__r?Object.fromEntries(__r):null")
        n_s = sum(1 for c in C if res[c["id"]]["score"] == c.get("score"))
        n_r = sum(1 for c in C if res[c["id"]]["rank"] == c.get("rank"))
        n_sr = sum(1 for c in C if res[c["id"]].get("sector_rank") == c.get("sector_rank"))
        print(f"   notes identiques {n_s}/{len(C)} · rangs identiques {n_r}/{len(C)} · rangs sectoriels {n_sr}/{len(C)}")
    except Exception as e:  # moteur JS absent
        print(f"   non exécuté : {e}")

    print("\n14. Taille des fichiers générés")
    for p in ("screener.html", "web/index.html", "web/data/main.json"):
        if os.path.exists(p):
            print(f"   {p} : {os.path.getsize(p) / 1e6:.2f} Mo")
    if os.path.isdir("web/data/charts"):
        fs = [os.path.getsize(os.path.join("web/data/charts", f)) for f in os.listdir("web/data/charts")]
        print(f"   web/data/charts : {len(fs)} fiches, {sum(fs) / 1e6:.1f} Mo (max {max(fs) / 1e3:.0f} Ko)")


if __name__ == "__main__":
    main(*sys.argv[1:])
