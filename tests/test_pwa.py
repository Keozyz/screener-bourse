"""Appli installable sur l'écran d'accueil : manifeste et icônes publiés en clair (nom et logo seulement),
tout le reste du site chiffré ; Chrome reconnaît la page comme installable."""
import json
import os
import secrets
import struct
import subprocess
import sys
import time

import encrypt_page as E
import site_build as SB
from chrome import Chrome, need_chrome, served

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def png_size(path):
    b = open(path, "rb").read(24)
    assert b[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", b[16:24])


def test_icones_aux_bonnes_tailles():
    assert png_size(os.path.join(ROOT, "icons/icon-192.png")) == (192, 192)
    assert png_size(os.path.join(ROOT, "icons/icon-512.png")) == (512, 512)
    assert png_size(os.path.join(ROOT, "icons/apple-touch-icon.png")) == (180, 180)


def test_manifeste():
    m = SB.MANIFEST
    assert m["short_name"] == "ScreenX" and m["display"] == "standalone" and m["start_url"] == "./"
    sizes = {i["sizes"] for i in m["icons"]}
    assert {"192x192", "512x512"} <= sizes and any(i["purpose"] == "maskable" for i in m["icons"])
    assert set(m) <= {"name", "short_name", "lang", "dir", "start_url", "scope", "display", "orientation",
                      "background_color", "theme_color", "icons"}  # rien d'autre que le nom, les couleurs et le logo


def test_mode_site_seulement():
    shell = SB.app_shell(open(os.path.join(ROOT, "template.html"), encoding="utf-8").read())
    assert shell.count('rel="manifest"') == 1 and 'apple-mobile-web-app-capable' in shell
    assert 'rel="manifest"' in E.password_page(b"0" * 16, site=True)
    assert 'rel="manifest"' not in E.password_page(b"0" * 16, b"0" * 12, b"x")  # fichier unique : pas d'icônes à côté


def _encrypted_site(tmp_path):
    src = tmp_path / "web"
    src.mkdir()
    (src / "index.html").write_text("<!DOCTYPE html><html><head><title>t</title></head><body><script>const ENC=/*__ENC__*/false;</script>/*__SUPA__*/null</body></html>")
    (src / "data").mkdir()
    (src / "data" / "main.json").write_text("{}")
    SB.write_pwa(str(src))
    env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_ACTIONS", "SUPABASE_URL", "SUPABASE_ANON_KEY")}
    env["PAGE_PASSWORD"] = secrets.token_urlsafe(24)
    r = subprocess.run([sys.executable, os.path.join(ROOT, "encrypt_page.py"), "--site", str(src), str(tmp_path / "site")],
                       env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return tmp_path / "site"


def test_chiffrement_garde_manifeste_et_icones_en_clair(tmp_path):
    site = _encrypted_site(tmp_path)
    files = sorted(str(p.relative_to(site)) for p in site.rglob("*") if p.is_file())
    assert files == ["app.bin", "data/main.json.bin", "fonts/OFL.txt", "fonts/ibm-plex-sans-latin-ext.woff2",
                     "fonts/ibm-plex-sans-latin.woff2", "icons/apple-touch-icon.png", "icons/icon-192.png",
                     "icons/icon-512.png", "index.html", "manifest.webmanifest", "sw.js"]
    assert json.loads((site / "manifest.webmanifest").read_text())["short_name"] == "ScreenX"


@need_chrome
def test_chrome_reconnait_une_appli_installable(tmp_path):
    site = _encrypted_site(tmp_path)
    with served(str(site)) as base, Chrome() as ch:
        ch.goto(base + "/index.html")
        time.sleep(1)
        m = ch.cmd("Page.getAppManifest")
        assert m["url"].endswith("/manifest.webmanifest") and not m.get("errors"), m.get("errors")
        assert json.loads(m["data"])["name"].startswith("ScreenX")
        errs = ch.cmd("Page.getInstallabilityErrors").get("installabilityErrors", [])
        assert errs == [], errs


@need_chrome
def test_police_hebergee_chargee_sur_la_page_de_connexion(tmp_path):
    site = _encrypted_site(tmp_path)
    page = (site / "index.html").read_text()
    assert "fonts.googleapis.com" not in page and "fonts.gstatic.com" not in page
    with served(str(site)) as base, Chrome() as ch:
        ch.goto(base + "/index.html")
        ch.js("window.__n=-1;document.fonts.load('600 14px \"IBM Plex Sans\"','Aé0€').then(a=>{window.__n=a.length});true")
        ch.wait("window.__n>0", 10)
        assert "IBM Plex Sans" in ch.js("getComputedStyle(document.body).fontFamily")
