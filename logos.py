# -*- coding: utf-8 -*-
"""Logos des sociétés téléchargés pendant la collecte et servis avec les données (U4, bug bounty du 16/12/2026).

Ouvrir une fiche ne fait plus aucune requête vers un site tiers : l'image est intégrée à la fiche
(data URI, chiffrée avec le reste du site). Sources inchangées : Financial Modeling Prep par symbole, sinon
l'icône du site de la société (service d'icônes de Google). Sans logo : la tuile aux initiales reste.

Sécurité : seuls des PNG / JPEG / GIF / WebP / ICO de moins de 24 Ko sont gardés (vérifiés par leur signature,
jamais de SVG, qui peut contenir du script).

Usage : python logos.py [--budget MINUTES] [SYMBOLE …]   -> data/logos.json, cache data/cache/logos/
"""
import argparse
import base64
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urlparse

import requests

CACHE = "data/cache/logos"
OUT = "data/logos.json"
TTL_OK, TTL_MISS = 30 * 86400, 7 * 86400
MAX_BYTES = 24 * 1024  # au-delà : icône du site, sinon initiales (taille du fichier unique)
UA = {"User-Agent": "screener-bourse research script admin@example.org"}
SIGS = ((b"\x89PNG\r\n\x1a\n", "image/png"), (b"\xff\xd8\xff", "image/jpeg"), (b"GIF87a", "image/gif"),
        (b"GIF89a", "image/gif"), (b"\x00\x00\x01\x00", "image/x-icon"))


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def mime_of(b):
    """Type d'image d'après la signature, None si ce n'est pas une image acceptée."""
    if not b or len(b) > MAX_BYTES or len(b) < 60:
        return None
    for sig, m in SIGS:
        if b.startswith(sig):
            return m
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "image/webp"
    return None


def is_placeholder(b):
    """Icône générique (globe) renvoyée par le service d'icônes quand le site n'en a pas : très petite."""
    return len(b) < 300


def domain_of(url):
    try:
        h = urlparse(url if "://" in (url or "") else "https://" + (url or "")).hostname or ""
    except ValueError:
        return ""
    return h[4:] if h.startswith("www.") else h


def sources(c):
    yield f"https://financialmodelingprep.com/image-stock/{quote(c['id'])}.png"
    d = domain_of(c.get("website"))
    if d:
        yield f"https://www.google.com/s2/favicons?domain={quote(d)}&sz=128"


def cache_path(cid):
    return os.path.join(CACHE, hashlib.sha1(cid.encode()).hexdigest()[:16] + ".json")


def fetch(c, session):
    """data URI du logo de c (cache), ou None."""
    p = cache_path(c["id"])
    if os.path.exists(p):
        d = json.load(open(p))
        age = time.time() - os.path.getmtime(p)
        if age < (TTL_OK if d.get("uri") else TTL_MISS):
            return d.get("uri")
    uri = None
    for url in sources(c):
        try:
            r = session.get(url, timeout=10, headers=UA)
        except requests.RequestException:
            continue
        m = mime_of(r.content) if r.status_code == 200 else None
        if m and not is_placeholder(r.content):
            uri = f"data:{m};base64," + base64.b64encode(r.content).decode()
            break
    json.dump({"uri": uri}, open(p, "w"))
    return uri


def main(budget=None, only=None):
    os.makedirs(CACHE, exist_ok=True)
    comps = json.load(open("data/screener.json"))["companies"]
    if only:
        comps = [c for c in comps if c["id"] in only]
    prev = {}
    if os.path.exists(OUT):
        prev = json.load(open(OUT)).get("items", {})
    t0, out = time.time(), {}
    s = requests.Session()

    def one(c):
        if budget and time.time() - t0 > budget * 60:  # au-delà du budget : logo déjà connu, sinon rien
            return c["id"], prev.get(c["id"])
        return c["id"], fetch(c, s)

    with ThreadPoolExecutor(max_workers=8) as ex:
        for cid, uri in ex.map(one, comps):
            if uri:
                out[cid] = uri
    if only:
        prev.update(out)
        out = prev
    json.dump({"updated": time.time(), "items": out}, open(OUT, "w"), separators=(",", ":"))
    kb = sum(len(v) for v in out.values()) / 1024
    log(f"Logos : {len(out)}/{len(comps)} sociétés, {kb:.0f} Ko")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=None, help="minutes au plus de téléchargement")
    ap.add_argument("only", nargs="*")
    a = ap.parse_args()
    main(a.budget, set(a.only) or None)
    sys.exit(0)
