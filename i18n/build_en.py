"""Assemble le dictionnaire anglais i18n/en.json à partir des fichiers i18n/parts/*.json.

Les libellés composés (« S&P {0} · <sélection> », « Thème : <thème> », « Définition : <métrique> »…) sont
déduits automatiquement de la traduction de leur partie variable, repères {n} décalés.

Usage : python i18n/build_en.py [--check]   (--check : liste les textes recensés par harvest.py sans traduction)
"""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# préfixe français (avec ses repères) -> préfixe anglais
PREFIXES = [
    ("S&P {0} · ", "S&P {0} · "),
    ("STOXX {0} · ", "STOXX {0} · "),
    ("France: over {0} · ", "France: over {0} · "),
    ("Thème : ", "Theme: "),
    ("Définition : ", "Definition: "),
    ("KPI sectoriels · ", "Sector KPIs · "),
    ("Médiane ", "Median "),
    ("US · ", "US · "),
    ("EU · ", "EU · "),
]


def shift(s, d):
    return re.sub(r"\{(\d+)\}", lambda m: "{%d}" % (int(m.group(1)) + d), s)


def compose(key, base):
    if ": " + key in base and base[": " + key].startswith(": "):  # définition KPI affichée sans le « : » de tête
        return base[": " + key][2:]
    for fr, en in PREFIXES:
        if key.startswith(fr):
            n = len(re.findall(r"\{\d+\}", fr))
            rest = shift(key[len(fr):], -n)
            if rest in base:
                return en + shift(base[rest], n)
    return None


def load_parts():
    d = {}
    for p in sorted(glob.glob(os.path.join(HERE, "parts", "*.json"))):
        for k, v in json.load(open(p, encoding="utf-8")).items():
            if k in d and d[k] != v:
                print(f"traductions différentes pour {k!r} : {d[k]!r} / {v!r}", file=sys.stderr)
            d[k] = v
    return d


def build():
    base = load_parts()
    harvested, clone = {}, False
    hp = os.path.join(HERE, "harvest.json")
    if os.path.exists(hp):
        harvested = json.load(open(hp, encoding="utf-8"))
    elif os.path.exists(os.path.join(HERE, "en.json")):  # clone neuf : le recensement n'est pas versionné, le dictionnaire si
        harvested, clone = json.load(open(os.path.join(HERE, "en.json"), encoding="utf-8")), True
    out = dict(base)
    # libellés composés : ceux recensés, plus ceux de chaque sélection et de chaque thème traduits
    keys = set(harvested)
    for k in base:
        if not k.startswith(tuple(p for p, _ in PREFIXES)):
            for fr, _ in PREFIXES[:4]:
                n = len(re.findall(r"\{\d+\}", fr))
                keys.add(fr + shift(k, n))
    fr1b = set() if clone else {"France: over {0} · " + k[len("S&P {0} · "):] for k in harvested if k.startswith("S&P {0} · ")}  # mêmes pages, univers français
    for k in keys | fr1b:
        if k not in out:
            v = compose(k, base)
            if v is not None:
                out[k] = v
    for k, v in out.items():  # les repères doivent correspondre
        a, b = sorted(set(re.findall(r"\{\d+\}", k))), sorted(set(re.findall(r"\{\d+\}", v)))
        if a != b:
            print(f"repères différents : {k!r} -> {v!r}", file=sys.stderr)
    # clés composées ajoutées sans être affichées nulle part : retirées si le recensement existe
    if harvested:
        out = {k: v for k, v in out.items() if k in base or k in harvested or k in fr1b}
    json.dump(dict(sorted(out.items())), open(os.path.join(HERE, "en.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=0)
    return out, harvested


FR = re.compile(r"[àâçéèêëîïôûùüÿœ]|\b(?:le|la|les|des|du|une?|et|ou|sur|dans|pour|par|avec|sans|est|sont|aux?|ces?|cette|qui|que)\b", re.I)

if __name__ == "__main__":
    out, harvested = build()
    print(len(out), "entrées")
    if "--check" in sys.argv:
        miss = [k for k in harvested if k not in out and FR.search(k)]
        for k in miss:
            print("  manque :", k)
        print(len(miss), "textes français sans traduction")
