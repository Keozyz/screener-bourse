"""Exécute un extrait JavaScript de template.html (node, sinon JavaScriptCore via osascript sur macOS)."""
import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = open(os.path.join(ROOT, "template.html"), encoding="utf-8").read()


def block(name):
    """Code entre /*NAME>*/ et /*<NAME*/ dans template.html (fonctions pures, sans DOM)."""
    return TPL[TPL.index(f"/*{name}>*/"):TPL.index(f"/*<{name}*/")]


def run(code, expr):
    """Exécute code puis renvoie la valeur JSON de expr."""
    src = code + f"\nJSON.stringify({expr});"
    if shutil.which("node"):
        cmd, inp = ["node", "-p", src], None
    elif shutil.which("osascript"):
        cmd, inp = ["osascript", "-l", "JavaScript", "-"], src
    else:
        pytest.skip("aucun moteur JavaScript (node ou osascript)")
    out = subprocess.run(cmd, input=inp, capture_output=True, text=True, check=True).stdout
    return json.loads(out)
