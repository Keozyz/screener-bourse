"""État de la vue dans l'adresse : encodage / décodage du hash (template.html)."""
import json

from jsengine import block, run

JS = block("HASH")


def enc(o):
    return run(JS, f"encodeState({json.dumps(o)})")


def dec(h):
    return run(JS, f"decodeState({json.dumps(h)})")


def test_defaults_and_empty_values_are_omitted():
    assert enc({"tab": "", "view": "essential", "sort": "score", "dir": -1, "q": ""}) == ""
    assert enc({"tab": "list", "idx": "SP500", "sort": "pe", "dir": 1}) == "#t=list&ix=SP500&s=pe&d=1"


def test_roundtrip_with_accents_spaces_and_symbols():
    o = {"tab": "list", "idx": "STOXX600", "sector": "Santé", "q": "l'oréal & co", "theme": "moat_large",
         "grade": "75", "fiche": "OCTV-SDB.ST", "dtab": "valo"}
    h = enc(o)
    assert " " not in h and "é" not in h
    assert dec(h) == o


def test_compare_list_and_dir():
    assert dec("#t=compare&c=NVDA,MCD,,AZN.L,SAP.DE,AAPL") == {"tab": "compare", "cmp": ["NVDA", "MCD", "AZN.L", "SAP.DE"]}
    assert dec("#d=1")["dir"] == 1 and dec("#d=x")["dir"] == -1


def test_garbage_is_ignored():
    assert dec("") == {} and dec(None) == {} and dec("#") == {}
    assert dec("#zz=1&=3&t&q=%E0%A4%A&constructor=x&__proto__=y") == {}   # clés inconnues, encodage invalide
    assert dec("#q=" + "a" * 300) == {}                                      # valeur trop longue


def test_commas_stay_readable():
    assert enc({"tab": "compare", "cmp": ["NVDA", "MC.PA"]}) == "#t=compare&c=NVDA,MC.PA"
