"""C1 : le build doit refuser des données d'une autre version du code ou incomplètes."""
import json
import os
import subprocess
import sys

import pytest

import build_check as BC

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = open(os.path.join(ROOT, "template.html"), encoding="utf-8").read()


def good():
    comp = {k: None for k in BC.COMPANY_FIELDS}
    comp.update(id="EOG", ticker="EOG", index="SP500", score=90, score_raw=0.8, rank=1, signal="Positive")
    p = {k: {} for k in BC.TOP_FIELDS}
    p.update(generated="2026-12-16 20:00", companies=[comp], previous=None, data_version=BC.DATA_VERSION)
    return p


def test_template_declares_current_version():
    assert BC.template_version(TPL) == BC.DATA_VERSION


def test_good_payload_passes():
    assert BC.problems(good(), TPL) == []


@pytest.mark.parametrize("field", BC.TOP_FIELDS)
def test_missing_top_field_fails(field):
    p = good()
    del p[field]
    assert any(f"DATA.{field}" in e for e in BC.problems(p, TPL))


@pytest.mark.parametrize("field", ["cyclical", "cyc_peak", "margin_avg", "stale", "score_raw"])
def test_missing_company_field_fails(field):
    p = good()
    del p["companies"][0][field]
    assert any(field in e for e in BC.problems(p, TPL))


def test_old_data_version_fails():
    p = good()
    p.pop("data_version")  # JSON de l'ancien pipeline (cas du 16/12 à 13 h 17)
    assert any("autre version" in e for e in BC.problems(p, TPL))


def test_old_signal_labels_fail():
    p = good()
    p["companies"][0]["signal"] = "Achat fort"
    assert any("Achat fort" in e for e in BC.problems(p, TPL))


def test_unchanged_generated_fails_after_collection(tmp_path):
    state = tmp_path / "last_build.json"
    BC.check(good(), TPL, str(state), require_new=True)
    with pytest.raises(BC.BuildError, match="n'a pas changé"):
        BC.check(good(), TPL, str(state), require_new=True)
    BC.check(good(), TPL, str(state), require_new=False)  # --html-only : mêmes données, autorisé


def test_html_only_on_old_json_exits_with_error(tmp_path):
    """Contrôle de recette 1 : on retire un champ volontairement, le build échoue avec un message clair."""
    p = good()
    del p["companies"][0]["score_raw"]
    (tmp_path / "screener.json").write_text(json.dumps(p))
    env = dict(os.environ, SCREENER_DATA=str(tmp_path), SCREENER_SITE=str(tmp_path / "web"))
    r = subprocess.run([sys.executable, "-W", "ignore", "update_data.py", "--html-only"], cwd=ROOT, env=env,
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 2
    assert "Build refusé" in r.stdout + r.stderr and "score_raw" in r.stdout + r.stderr
    assert not (tmp_path / "web" / "index.html").exists()
