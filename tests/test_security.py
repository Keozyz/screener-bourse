"""Sécurité des comptes et de la page : mots de passe faibles refusés, freinage des essais,
vérification anti-robot, mot de passe actuel exigé, politique de sécurité du contenu, n.d. masqués."""
import json
import re

import encrypt_page as E
from jsengine import TPL, run

STORE = "const store=(()=>{const m={};return {get:k=>k in m?m[k]:null,set:(k,v)=>{m[k]=String(v);},remove:k=>{delete m[k];}};})();const SUPA=null;"
SEC = TPL[TPL.index("/* ---- sécurité des comptes"):TPL.index("const ACCT={")]
JS = STORE + SEC


def test_mots_de_passe_faibles_refuses():
    bad = ["court", "azerty123456", "motdepasse2024!", "Soleil1234!!", "aaaaaaaaaaaa", "abcdefghijkl", "totoXx99!!abc"]
    for pw in bad:
        assert run(JS, f"pwCheck({json.dumps(pw)},'toto@example.org')") != "", pw
    for pw in ["Bonne-Phrase-42!", "cheval agrafe pile correcte"]:
        assert run(JS, f"pwCheck({json.dumps(pw)},'toto@example.org')") == "", pw
    assert run(JS, "pwScore('cheval agrafe pile correcte')") == 3 and run(JS, "pwScore('court')") == 0


def test_freinage_apres_cinq_echecs():
    r = run(JS, "(()=>{for(let i=0;i<4;i++)lockFail();const a=lockWait();lockFail();const b=lockWait();lockFail();const c=lockWait();lockReset();return [a,b,c,lockWait()]})()")
    assert r[0] == 0 and 25 <= r[1] <= 30 and 55 <= r[2] <= 60 and r[3] == 0
    r = run(JS, "(()=>{for(let i=0;i<30;i++)lockFail();return lockWait()})()")
    assert r <= 900


def test_jeton_anti_robot_joint():
    js = JS.replace("const SUPA=null;", "const SUPA={url:'u',key:'k',captcha:'1x0000'};")
    assert "anti-robot" in run(js, "(()=>{try{capBody({email:'a'});return ''}catch(e){return e.message}})()")
    assert run(js, "(()=>{CAP.tok='T';return capBody({email:'a'}).gotrue_meta_security.captcha_token})()") == "T"
    assert run(JS, "JSON.stringify(capBody({email:'a'}))") == '{"email":"a"}'  # sans captcha configuré : inchangé


def test_changement_exige_mot_de_passe_actuel_et_deconnecte_les_autres():
    i = TPL.index("else if(kind==='newpw')")
    seg = TPL[i:TPL.index("}catch(x){ACCT.err", i)]
    assert "aPwOld" in seg and "grant_type=password" in seg and "scope=others" in seg and "pwCheck(" in seg
    assert "aPwOld" in TPL and "scope=global" in TPL


def test_config_captcha():
    KEY = "sb_publishable_" + "x" * 30
    base = {"SUPABASE_URL": "https://abcd1234.supabase.co", "SUPABASE_ANON_KEY": KEY}
    assert "captcha" not in json.loads(E.supa_config(base))
    assert json.loads(E.supa_config(dict(base, SUPABASE_CAPTCHA_SITEKEY="0x4AAAAAAAabcdefghij")))["captcha"] == "0x4AAAAAAAabcdefghij"
    assert "captcha" not in json.loads(E.supa_config(dict(base, SUPABASE_CAPTCHA_SITEKEY="<script>")))
    assert E.password_warning("court") and E.password_warning("une longue phrase de passe") is None


def test_csp_et_cadre():
    m = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', TPL)
    assert m and "connect-src 'self' https://*.supabase.co" in m.group(1) and "object-src 'none'" in m.group(1)
    assert "FRAMED" in TPL and "!FRAMED&&" in TPL
    assert "screener_fail" in open(E.__file__, encoding="utf-8").read()


def test_nd_masques():
    assert run("const D='<span class=\"mut\" title=\"non disponible\">n.d.</span>';" + re.search(r"const isND = .*?\n", TPL).group(0),
               "[isND(D),isND('12 %'),isND(''),isND(null)]") == [True, False, True, True]
    assert "dropND($('#dbody'))" in TPL
