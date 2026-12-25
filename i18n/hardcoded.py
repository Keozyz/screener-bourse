"""Détecte le texte français codé en dur dans src/ qui n'a pas de traduction dans i18n/en.json.

Découpe le gabarit en fragments de texte (entre balises, chaînes JavaScript, morceaux de gabarits `…${}…`),
garde ceux qui ont l'air français, remplace nombres et dates par {n} comme le fait la page, et cherche chaque
fragment dans les clés du dictionnaire (un fragment peut n'être qu'une partie d'une phrase traduite).
Les fragments écartés volontairement (commentaires, messages de console, en-têtes CSV…) sont dans i18n/ignore.txt.

Usage : python i18n/hardcoded.py   -> liste des fragments sans traduction (code de sortie 1 s'il y en a)
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import site_build as SB  # noqa: E402

MON = (r"janv\.?|févr\.?|mars|avr\.?|mai|juin|juil\.?|août|sept\.?|oct\.?|nov\.?|déc\.?|janvier|février|avril|juillet|"
       r"septembre|octobre|novembre|décembre")
TOK = re.compile(r"\d{1,2}(?:er)?\s(?:" + MON + r")(?!\w)(?:\s\d{4})?|\d{4}-\d{2}-\d{2}|"
                 r"[+\-−]?[$€£]?\d(?:[\d\u202f\u00a0 ]*\d)?(?:[.,]\d+)?(?:[\u202f\u00a0 ]?(?:%|×|x|pts?|Md|bn|M|k)(?!\w))?")
FR = re.compile(r"[àâçéèêëîïôûùüÿœ]|\b(?:le|la|les|des|du|une?|et|ou|sur|dans|pour|par|avec|sans|est|sont|aux?|"
                r"ces?|cette|qui|que|depuis|selon|entre|vers)\b", re.I)


def norm(s):
    s = re.sub(r"\s+", " ", s).strip()
    s = TOK.sub("{}", s)
    return re.sub(r"\{\d+\}", "{}", s)


def fragments(tpl):
    # tables de données traduites par leur propre code (industries, lieux, pays, secteurs) et moteur de traduction
    for b in ("PLACES", "I18N"):
        tpl = re.sub(r"/\*%s>\*/[\s\S]*?/\*<%s\*/" % (b, b), " ", tpl)
    tpl = re.sub(r"/\*[\s\S]*?\*/", " ", tpl)                       # commentaires de bloc
    tpl = re.sub(r"(?m)(^|[^:'\"`\\])//[^\n]*", r"\1", tpl)          # commentaires de ligne
    tpl = re.sub(r"<style[\s\S]*?</style>", " ", tpl)
    out = []
    for m in re.finditer(r"'((?:[^'\\\n]|\\.)*)'|\"((?:[^\"\\\n]|\\.)*)\"|`((?:[^`\\]|\\.)*)`|>([^<>`'\"]+)<", tpl):
        s = next(g for g in m.groups() if g is not None)
        for part in re.split(r"\$\{(?:[^{}]|\{[^{}]*\})*\}|<[^>]*>", s):  # morceaux entre interpolations et balises
            part = part.replace("\\'", "'").replace("&amp;", "&").replace("&nbsp;", " ")
            part = part.replace("&gt;", ">").replace("&lt;", "<")
            part = re.sub(r"^%\s*", "", part)  # « % » qui suit une interpolation de nombre
            part = re.sub(r"^[\s·:;,()\-–—/|]+|[\s·:;,(\-–—/|]+$", "", part)
            if re.search(r"=>|\$\{|\bconst |\breturn\b|\(\)\s*[;{]|\{n:|\.map\(", part):
                continue  # morceau de code pris dans un gabarit imbriqué : ses chaînes sont examinées séparément
            if len(re.findall(r"[^\W\d_]", part)) >= 3 and FR.search(part):
                out.append(part)
    return out


def main():
    tpl = SB.template()
    en = json.load(open(os.path.join(HERE, "en.json"), encoding="utf-8"))
    hay = "\n".join(norm(k) for k in en)
    ign = set()
    p = os.path.join(HERE, "ignore.txt")
    if os.path.exists(p):
        ign = {l.strip() for l in open(p, encoding="utf-8") if l.strip() and not l.startswith("#")}
    miss = []
    for f in dict.fromkeys(fragments(tpl)):
        n = norm(f)
        if n in ign or f in ign:
            continue
        # un fragment avec repères : chaque morceau fixe doit figurer dans une même clé
        parts = [x for x in n.split("{}") if len(x.strip()) >= 2]
        if parts and any(all(x in k for x in parts) for k in hay.split("\n") if parts[0] in k):
            continue
        miss.append(f)
    return miss


if __name__ == "__main__":
    m = main()
    for f in m:
        print(f)
    print(len(m), "fragments sans traduction", file=sys.stderr)
    sys.exit(1 if m else 0)
