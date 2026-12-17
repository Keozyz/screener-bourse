"""Configuration des comptes injectée au chiffrement : jamais de clé secrète, comptes inactifs si un secret manque."""
import json

import encrypt_page as E

KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJyb2xlIjoiYW5vbiJ9.abcdefghijklmnop"


def test_absent_secrets_disable_accounts():
    assert E.supa_config({}) == b"null"


def test_valid_public_config():
    r = json.loads(E.supa_config({"SUPABASE_URL": "https://abcd1234.supabase.co/", "SUPABASE_ANON_KEY": KEY}))
    assert r == {"url": "https://abcd1234.supabase.co", "key": KEY}
    # adresse copiée avec le chemin de l'API : ramenée à l'adresse du projet
    r2 = json.loads(E.supa_config({"SUPABASE_URL": "https://abcd1234.supabase.co/rest/v1/", "SUPABASE_ANON_KEY": KEY}))
    assert r2["url"] == "https://abcd1234.supabase.co"
    assert json.loads(E.supa_config({"SUPABASE_URL": "https://abcd1234.supabase.co", "SUPABASE_ANON_KEY": "sb_publishable_" + "x" * 30}))["key"].startswith("sb_publishable_")


def test_invalid_or_secret_values_are_refused():
    for url, key in (("http://abcd.supabase.co", KEY), ("https://evil.example.com", KEY), ("https://abcd.supabase.co", "court"),
                     ("https://abcd.supabase.co", "sb_secret_" + "x" * 30), ("https://abcd.supabase.co", KEY + "</script>")):
        assert E.supa_config({"SUPABASE_URL": url, "SUPABASE_ANON_KEY": key}) == b"null"


def test_marker_present_in_template():
    assert open("template.html", encoding="utf-8").read().count("/*__SUPA__*/null") == 1
