"""Choisit le type de mise à jour à lancer (utilisé par GitHub Actions toutes les 30 minutes).

  full  : collecte complète (états financiers, KPI, notes)  le samedi matin, ou si la dernière date de plus de 8 jours
  quick : cours, signaux techniques et notes du jour        en semaine après la clôture européenne (17 h 40 UTC)
                                                            puis américaine (21 h 25 UTC)
  news  : actualités seulement                              le reste du temps

Usage : python plan_run.py            -> affiche le mode
        python plan_run.py done MODE  -> enregistre qu'une mise à jour MODE vient de réussir
"""
import datetime as dt
import json
import os
import sys

STATE = "data/state.json"
now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


def load():
    try:
        return json.load(open(STATE))
    except Exception:
        return {}


def last(st, k):
    return dt.datetime.fromisoformat(st[k]) if st.get(k) else dt.datetime(2000, 1, 1)


def choose():
    forced = os.environ.get("MODE", "auto")
    if forced in ("full", "quick", "news"):
        return forced
    st = load()
    refused = now - last(st, "refus") < dt.timedelta(hours=20)  # refusée par garde.py : nouvel essai le lendemain, pas toutes les 30 minutes
    if not os.path.exists("data/screener.json") or (now - last(st, "full") > dt.timedelta(days=8) and not refused):
        return "full"
    if now.weekday() == 5 and now.hour >= 7 and last(st, "full").date() < now.date() and not refused:
        return "full"
    if now.weekday() < 5:
        slots = [now.replace(hour=17, minute=40, second=0, microsecond=0),
                 now.replace(hour=21, minute=25, second=0, microsecond=0)]
        due = [s for s in slots if now >= s]
        if due and max(last(st, "quick"), last(st, "full")) < due[-1]:
            return "quick"
    return "news"


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "done":
        st = load()
        st[sys.argv[2]] = now.isoformat(timespec="seconds")
        os.makedirs("data", exist_ok=True)
        json.dump(st, open(STATE, "w"), indent=1)
    else:
        print(choose())
