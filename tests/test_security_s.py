"""Audit du 17/12/2026, bloc S : mot de passe court bloquant (S1), clé mémorisée datée et liée au sel (S2),
refus d'affichage dans un cadre (S3), actions figées (S4), journaux sans corps de réponse (S5), liste Supabase (S6).

Aucun mot de passe n'est écrit ici : ceux des tests sont tirés au hasard à chaque exécution et jamais affichés."""
import base64
import json
import os
import re
import secrets
import subprocess
import sys
import time

import pytest

import encrypt_page as E
from chrome import Chrome, need_chrome, served

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WF = open(os.path.join(ROOT, ".github/workflows/update.yml"), encoding="utf-8").read()


def pw(n):
    return secrets.token_urlsafe(n)[:n]


def build(tmp, password, *, salt="v1", weak=False, ci=False):
    """Chiffre une petite page témoin dans tmp/<salt>/index.html via le script, comme le workflow."""
    src = tmp / "app.html"
    src.write_text("<!DOCTYPE html><html><body><p id='ok'>CONTENU-DECHIFFRE</p></body></html>")
    out = tmp / salt / "index.html"
    env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_ACTIONS", "ALLOW_WEAK_PASSWORD")}
    env.update(PAGE_PASSWORD=password, PAGE_SALT=salt)
    if weak:
        env["ALLOW_WEAK_PASSWORD"] = "1"
    if ci:
        env["GITHUB_ACTIONS"] = "true"
    return subprocess.run([sys.executable, os.path.join(ROOT, "encrypt_page.py"), str(src), str(out)],
                          env=env, capture_output=True, text=True), out


# ---------- S1
def test_s1_mot_de_passe_court_bloque_le_build(tmp_path):
    p = pw(10)
    r, out = build(tmp_path, p)
    assert r.returncode != 0 and not out.exists()
    assert p not in r.stdout + r.stderr  # jamais affiché
    assert "14 caractères" in r.stderr


def test_s1_derogation_locale_seulement(tmp_path):
    p = pw(10)
    r, out = build(tmp_path, p, weak=True)
    assert r.returncode == 0 and out.exists() and p not in r.stdout + r.stderr
    r, _ = build(tmp_path, p, weak=True, ci=True)  # ignorée sur GitHub Actions
    assert r.returncode != 0
    r, _ = build(tmp_path, pw(20))
    assert r.returncode == 0


# ---------- S2
def test_s2_nom_de_cle_lie_au_sel():
    assert E.salt_version({"PAGE_SALT": "v2"}) == "v2" and E.salt_version({}) == "v1"
    assert re.fullmatch(r"h[0-9a-f]{12}", E.salt_version({"PAGE_SALT": "sel avec espaces/é"}))
    page = E.password_page(b"0" * 16, site=True)
    assert 'KEY="screener_key_v1"' in page and "TTL=30*864e5" in page and "exp:Date.now()+TTL" in page
    assert 'LS.set(KEY,btoa(' not in page  # plus jamais la clé brute sans date


def _derived_b64(password, salt):
    os.environ["PAGE_SALT"] = salt
    try:
        return base64.b64encode(E.derive(password, E.site_salt())).decode()
    finally:
        os.environ.pop("PAGE_SALT", None)


@need_chrome
def test_s2_cle_expiree_ou_autre_sel_ignoree(tmp_path):
    p = pw(20)
    for salt in ("v1", "v2"):
        r, _ = build(tmp_path, p, salt=salt)
        assert r.returncode == 0
    k1 = _derived_b64(p, "v1")
    day = 864e5
    with served(str(tmp_path)) as base, Chrome() as ch:
        def visit(salt, store):
            ch.goto(base + f"/{salt}/index.html")
            ch.js("localStorage.clear()")
            for k, v in store.items():
                ch.js(f"localStorage.setItem({json.dumps(k)},{json.dumps(v)})")
            ch.goto(base + f"/{salt}/index.html")
            time.sleep(1.5)
            return ch.js("({opened:!!document.getElementById('ok'),form:!!document.getElementById('p'),"
                         "keys:Object.keys(localStorage).filter(k=>k.startsWith('screener_key'))})")
        now = time.time() * 1000
        ok = visit("v1", {"screener_key_v1": json.dumps({"k": k1, "exp": now + day})})
        assert ok["opened"]  # clé valide : ouverture directe
        exp = visit("v1", {"screener_key_v1": json.dumps({"k": k1, "exp": now - 1000})})
        assert exp == {"opened": False, "form": True, "keys": []}  # expirée : supprimée, mot de passe redemandé
        bad = visit("v1", {"screener_key_v1": "illisible"})
        assert bad == {"opened": False, "form": True, "keys": []}
        legacy = visit("v1", {"screener_key": k1})  # ancien format brut, sans date
        assert legacy == {"opened": False, "form": True, "keys": []}
        other = visit("v2", {"screener_key_v1": json.dumps({"k": k1, "exp": now + day})})
        assert other == {"opened": False, "form": True, "keys": []}  # PAGE_SALT changé : ancienne clé ignorée et effacée
        # « Se souvenir » : stocke {k, exp} à 30 jours
        ch.goto(base + "/v1/index.html")
        ch.js("localStorage.clear()")
        ch.goto(base + "/v1/index.html")
        ch.js(f"document.getElementById('p').value={json.dumps(p)};document.getElementById('r').checked=true;"
              "document.getElementById('f').requestSubmit()")
        ch.wait("document.getElementById('ok')", 30)
        o = json.loads(ch.js("localStorage.getItem('screener_key_v1')"))
        assert o["k"] == k1 and 29.9 * day < o["exp"] - time.time() * 1000 <= 30 * day


def test_s2_bouton_oublier_et_lisezmoi():
    tpl = open(os.path.join(ROOT, "template.html"), encoding="utf-8").read()
    js = tpl[tpl.index("/*FORGET>*/"):tpl.index("/*<FORGET*/")]
    assert "localStorage.removeItem" in js and "sessionStorage.removeItem('screener_k')" in js and "location.reload()" in js
    assert 'id="forgetBtn"' in tpl and "Oublier cet appareil" in tpl
    sb = open(os.path.join(ROOT, "site_build.py"), encoding="utf-8").read()
    assert "localStorage.getItem('screener_key')" not in sb  # l'interface ne relit plus la clé brute
    doc = open(os.path.join(ROOT, "LISEZMOI.md"), encoding="utf-8").read()
    assert "seul un nouveau secret `PAGE_PASSWORD` le bloque" in doc and "PAGE_SALT" in doc


# ---------- S3
@need_chrome
def test_s3_page_de_mot_de_passe_dans_un_cadre(tmp_path):
    r, _ = build(tmp_path, pw(20))
    assert r.returncode == 0
    (tmp_path / "cadre.html").write_text("<!DOCTYPE html><iframe id='f' src='v1/index.html' width=600 height=400></iframe>")
    with served(str(tmp_path)) as base, Chrome() as ch:
        ch.goto(base + "/cadre.html")
        time.sleep(1)
        res = ch.js("(()=>{const d=document.getElementById('f').contentDocument;const f=d.getElementById('f');"
                    "return {form:f?getComputedStyle(f).display:null,input:d.getElementById('p')?d.getElementById('p').getClientRects().length:0,"
                    "link:!!d.querySelector('#framed a[target=_blank]')};})()")
        assert res == {"form": "none", "input": 0, "link": True}
        ch.goto(base + "/v1/index.html")  # hors cadre : formulaire normal
        assert ch.js("getComputedStyle(document.getElementById('f')).display") != "none"


@need_chrome
def test_s3_appli_dans_un_cadre():
    if not os.path.exists(os.path.join(ROOT, "web/index.html")):
        pytest.skip("site local absent (update_data.py --html-only)")
    tmp = os.path.join(ROOT, "web", "_cadre_test.html")
    open(tmp, "w").write("<!DOCTYPE html><iframe id='f' src='index.html' width=900 height=600></iframe>")
    try:
        with served(ROOT) as base, Chrome() as ch:
            ch.goto(base + "/web/_cadre_test.html")
            time.sleep(3)
            res = ch.js("(()=>{const w=document.getElementById('f').contentWindow,d=w.document;"
                        "return {data:typeof w.__DATA__,app:getComputedStyle(d.querySelector('.app')).display,"
                        "rows:d.querySelectorAll('#tbl tbody tr').length,link:!!d.querySelector('#framed a')};})()")
            assert res == {"data": "undefined", "app": "none", "rows": 0, "link": True}
    finally:
        os.remove(tmp)


# ---------- S4
def test_s4_actions_figees_sur_sha():
    uses = re.findall(r"uses:\s*(\S+)(.*)", WF)
    assert len(uses) == 7
    for ref, comment in uses:
        assert re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", ref), ref
        assert re.search(r"#\s*v\d+\.\d+\.\d+", comment), ref
    dep = open(os.path.join(ROOT, ".github/dependabot.yml"), encoding="utf-8").read()
    assert "package-ecosystem: github-actions" in dep and "interval: weekly" in dep
    assert "persist-credentials: false" in WF


def _steps():
    return re.split(r"\n      - ", WF)


def test_s4_secrets_limites_aux_etapes_utiles():
    for st in _steps():
        if "secrets." in st:
            assert ("Chiffrement du site" in st) or ("Garder le service de comptes actif" in st) \
                or st.startswith("name: Notifications\n"), st[:80]
        if "ALERT_SECRET" in st:  # lot 7 : lu par une seule étape, sans la clé du site ni le mot de passe
            assert st.startswith("name: Notifications\n") and "PAGE_PASSWORD" not in st and "ANON_KEY" not in st


# ---------- S5
def test_s5_aucun_corps_de_reponse_dans_les_journaux():
    step = next(s for s in _steps() if "Garder le service de comptes actif" in s)
    assert "head -c" not in step and "$R" not in step
    msgs = re.findall(r'\becho\s+"([^"]*)"', WF)  # tout ce que le workflow affiche
    assert msgs
    for m in msgs:  # seulement des messages fixes, le code HTTP ($C) ou la sortie de plan_run.py
        assert set(re.findall(r"\$\(?(\w+)", m)) <= {"C", "python"}, m


# ---------- S6
def test_s6_liste_supabase_et_controle_captcha():
    doc = open(os.path.join(ROOT, "LISEZMOI.md"), encoding="utf-8").read()
    for item in ("Confirm email", "Turnstile", "leaked passwords", "longueur minimale du mot de passe 10",
                 "Rate Limits", "Redirect URLs"):
        assert item in doc, item
    assert doc.count("- [ ]") >= 6
    step = next(s for s in _steps() if "Garder le service de comptes actif" in s)
    assert "/auth/v1/signup" in step and "captcha" in step and '{"email":"","password":""}' in step


def test_s7_version_du_sel_transmise_au_chiffrement():
    y = open(os.path.join(ROOT, ".github", "workflows", "update.yml"), encoding="utf-8").read()
    step = y[y.index("- name: Chiffrement du site"):]
    assert "PAGE_SALT: ${{ vars.PAGE_SALT || secrets.PAGE_SALT || 'v1' }}" in step[:step.index("run: |")]
