"""Mot de passe oublié / changement de mot de passe."""
from pathlib import Path

from tests.jsengine import run

TPL = (Path(__file__).resolve().parent.parent / "template.html").read_text(encoding="utf-8")


def _fn(name):
    i = TPL.index("function " + name)
    return TPL[i:TPL.index("\n}", i) + 2]


def test_lien_de_reinitialisation_lu_dans_l_adresse():
    js = _fn("authHash")
    r = run(js, "JSON.stringify(authHash('#access_token=a&refresh_token=b&expires_in=3600&type=recovery'))")
    assert '"type":"recovery"' in r and '"access_token":"a"' in r
    r = run(js, "authHash('#error=access_denied&error_code=otp_expired').error")
    assert "expiré" in r


def test_message_meme_mot_de_passe_en_francais():
    r = run(_fn("sbErr"), "sbErr({error_code:'same_password',msg:'New password should be different from the old password.'},422)")
    assert r == "Le nouveau mot de passe doit être différent de l'ancien."


def test_confirmation_et_changement_depuis_mon_compte():
    assert "id=\"aPw2\"" in TPL or "pw('aPw2'" in TPL
    assert "Les deux mots de passe ne sont pas identiques." in TPL
    assert 'data-amode="chpw"' in TPL
    assert "/auth/v1/recover?redirect_to=" in TPL
