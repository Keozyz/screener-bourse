import json
import os

import encrypt_page as EP
import site_build as SB

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = SB.template()
PAYLOAD = {"generated": "2026-12-16 14:00", "news": {"items": []},
           "companies": [{"id": "MC.PA", "score": 71, "spark": [1, 2], "chart": {"c": [1, 2]}, "summary": "LVMH",
                          "news": [{"t": "x"}], "seg": {}, "series": {"years": []}},
                         {"id": "BRK-B", "score": 9}, {"id": "OCTV-SDB.ST", "score": 50}]}


def test_split_keeps_every_field_once():
    main, det = SB.split_payload(PAYLOAD)
    assert main["split"] is True and len(main["companies"]) == 3
    for orig, light in zip(PAYLOAD["companies"], main["companies"]):
        merged = dict(light, **det[orig["id"]])
        assert merged == {k: v for k, v in orig.items() if k != "spark"}
        assert not set(light) & set(SB.DETAIL_KEYS)
    assert SB.sparks(det) == {"MC.PA": [0, 44]}                     # mini-graphiques : fichier à part, lu après la liste
    assert det["MC.PA"]["chart"] == {"c": [1, 2]}


def test_small_charts_keep_shape_and_colour():
    assert SB.small_chart([100, 150, 200]) == [0, 22, 44] and SB.small_chart([5, 5]) == [0, 0] and SB.small_chart([1]) is None and SB.small_chart(None) is None
    for v in ([100, 200, 99.99], [100, 200, 100.01], [100, 100.01, 300, 100.005]):
        q = SB.small_chart(v)
        assert (q[-1] >= q[0]) == (v[-1] >= v[0]) and min(q) >= 0 and max(q) <= 45


def test_fields_never_read_by_the_page_stay_out():
    tpl = TEMPLATE
    import re
    import scoring
    src = open(scoring.__file__, encoding="utf-8").read()
    for k in SB.PAGE_DROP:
        assert not re.search(rf"(?<![\w$]){k}(?![\w$])", tpl), f"{k} est lu par la page"
        assert f'"{k}"' not in src, f"{k} sert à la note"
    main, det = SB.split_payload({"companies": [{"id": "A", "chg_5d": 1, "pe_norm": 2}], "etfs": [{"id": "B", "spark": [1, 2]}]})
    assert main["companies"] == [{"id": "A", "pe_norm": 2}] and "spark" not in main["etfs"][0] and SB.sparks(det) == {"B": [0, 44]}


def test_page_is_the_exact_assembly_of_its_sources():
    import glob
    import re
    src = os.path.join(ROOT, "src")
    rd = lambda n: open(os.path.join(src, n), encoding="utf-8").read()
    page = rd("page.html")
    names = re.findall(r"(?m)^/\*@@ (\S+) \*/$", page)
    assert sorted(names) == sorted(os.path.relpath(f, src) for f in glob.glob(os.path.join(src, "*", "*")))      # aucun fichier oublié ni en double
    assert "/*@@" not in TEMPLATE and all(rd(n).endswith("\n") and TEMPLATE.count(rd(n)) == 1 for n in names)
    assert len(TEMPLATE) == len(page) + sum(len(rd(n)) - len(f"/*@@ {n} */\n") for n in names)


def test_file_ids_are_safe():
    assert SB.file_id("OCTV-SDB.ST") == "OCTV-SDB.ST" and SB.file_id("A/B ^C") == "A_B__C"


def test_app_shell_defers_app_until_data():
    html = SB.app_shell(TEMPLATE)
    assert 'type="text/x-screener-app" id="app"' in html and "const DATA = window.__DATA__;" in html
    assert html.index('id="app"') < html.index("window.__fetchJSON('data/main.json'")
    assert SB.ENC_MARK in html


def test_write_site(tmp_path):
    out = tmp_path / "web"
    sizes = SB.write_site(PAYLOAD, TEMPLATE, str(out))
    assert set(sizes) == {"index.html", "data/main.json", "data/live.json", "data/i18n/en.json", "data/charts/MC.PA.json", "data/charts/BRK-B.json",
                          "data/charts/OCTV-SDB.ST.json", "data/alerts.json", "data/table.json", "data/spark.json"}
    main = json.loads((out / "data" / "main.json").read_text())
    assert "chart" not in main["companies"][0]


def test_encrypted_site_roundtrip(tmp_path, monkeypatch):
    web, site = tmp_path / "web", tmp_path / "site"
    SB.write_site(PAYLOAD, TEMPLATE, str(web))
    monkeypatch.setenv("PAGE_PASSWORD", "mot-de-passe-de-test")
    EP.encrypt_site(str(web), str(site), "mot-de-passe-de-test")
    files = {str(p.relative_to(site)) for p in site.rglob("*") if p.is_file()}
    assert files == {"index.html", "app.bin", "data/main.json.bin", "data/live.json.bin", "data/i18n/en.json.bin", "data/charts/MC.PA.json.bin",
                     "data/charts/BRK-B.json.bin", "data/charts/OCTV-SDB.ST.json.bin",
                     # appli installable : seuls le manifeste, les icônes et la police sont en clair
                     "manifest.webmanifest", "icons/icon-192.png", "icons/icon-512.png", "icons/apple-touch-icon.png",
                     "fonts/ibm-plex-sans-latin.woff2", "fonts/ibm-plex-sans-latin-ext.woff2", "fonts/OFL.txt", "sw.js", "data/alerts.json.bin", "data/table.json.bin", "data/spark.json.bin"}
    key = EP.derive("mot-de-passe-de-test", EP.site_salt())
    main = json.loads(EP.decrypt_blob(key, (site / "data" / "main.json.bin").read_bytes()))
    assert main["companies"][1]["id"] == "BRK-B"
    app = EP.decrypt_blob(key, (site / "app.bin").read_bytes()).decode()
    assert "const ENC=true" in app
    page = (site / "index.html").read_text()
    assert page.count("async function open_") == 1 and 'fetch("app.bin' in page
    assert "LVMH" not in page and all(b"LVMH" not in (site / f).read_bytes() for f in files)  # rien en clair


def test_single_file_password_page_unchanged():
    page = EP.password_page(EP.site_salt(), b"123456789012", b"ct")
    assert page.count("async function open_") == 1 and "app.bin" not in page and "__SITE_OPEN__" not in page
