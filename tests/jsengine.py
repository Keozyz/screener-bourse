"""Exécute un extrait JavaScript de src/ (node, sinon JavaScriptCore via osascript sur macOS)."""
import site_build as SB
import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = SB.template()


def block(name):
    """Code entre /*NAME>*/ et /*<NAME*/ dans src/ (fonctions pures, sans DOM)."""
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
