"""Comptes et « Quoi de neuf » : retour des liens e-mail, fusion des listes, mémoire des visites, évènements signalés."""
import re

from jsengine import TPL, block, run

NUL = re.search(r"const nul = .*?;.*?\n", TPL).group(0)
GRADE = re.search(r"const gradeOf = .*?\n", TPL).group(0)
JS = NUL + GRADE + block("ACCT")


def test_email_link_hash_is_read():
    r = run(JS, "authHash('#access_token=AT&expires_at=2000000000&refresh_token=RT&token_type=bearer&type=recovery')")
    assert r == {"access_token": "AT", "refresh_token": "RT", "expires_at": 2000000000, "type": "recovery"}
    assert "expiré" in run(JS, "authHash('#error=access_denied&error_code=otp_expired&error_description=Email+link+is+invalid').error")
    # un lien de vue ordinaire n'est pas un retour de connexion
    assert run(JS, "authHash('#t=list&ix=SP500&f=AAPL')") is None
    assert run(JS, "authHash('')") is None


def test_error_messages_in_french():
    assert run(JS, "sbErr({error_code:'invalid_credentials',msg:'Invalid login credentials'},400)") == "E-mail ou mot de passe incorrect."
    # pas de confirmation qu'une adresse a un compte (énumération des comptes)
    assert "existe déjà" not in run(JS, "sbErr({msg:'User already registered'},422)")
    assert "injoignable" in run(JS, "sbErr(null,0)")
    assert run(JS, "sbErr({},500)").endswith("(500).")


def test_device_and_account_lists_are_merged():
    r = run(JS, "wlMerge([{id:'AAPL',d:'2026-12-10',px:200},{id:'MC.PA',d:null,px:null}],[{id:'AAPL',d:'2026-11-01',px:180},{id:'NVDA',d:'2026-12-01',px:150},{x:1}])")
    assert r == [{"id": "AAPL", "d": "2026-11-01", "px": 180}, {"id": "MC.PA", "d": None, "px": None}, {"id": "NVDA", "d": "2026-12-01", "px": 150}]


def test_visit_memory_compares_with_previous_data_date():
    c1 = "[{id:'A',last_px:100,score:61.4,signal:'Positive'}]"
    c2 = "[{id:'A',last_px:110,score:58,signal:'Neutre'},{id:'B',last_px:5,score:40}]"
    m1 = run(JS, f"wnRoll(null,'2026-12-15',{c1})")
    assert m1["base"] is None and m1["cur"]["items"]["A"] == {"px": 100, "s": 61, "g": "Positive"}
    # même date de données : la base ne bouge pas, une action ajoutée entre dans la photo
    m1b = run(JS, f"wnRoll({{base:null,cur:{{gen:'2026-12-15',items:{{A:{{px:100,s:61,g:'Positive'}}}}}}}},'2026-12-15',{c2})")
    assert m1b["base"] is None and m1b["cur"]["items"]["A"]["px"] == 100 and "B" in m1b["cur"]["items"]
    # nouvelles données : l'ancienne photo devient la base de comparaison
    m2 = run(JS, f"wnRoll({{cur:{{gen:'2026-12-15',items:{{A:{{px:100,s:61,g:'Positive'}}}}}}}},'2026-12-16',{c2})")
    assert m2["base"]["gen"] == "2026-12-15" and m2["cur"]["items"]["A"]["px"] == 110
    assert run(JS, "wnPick({cur:{gen:'2026-12-15'}},{cur:{gen:'2026-12-16'}}).cur.gen") == "2026-12-16"
    assert run(JS, "wnPick({cur:{gen:'2026-12-15'}},null).cur.gen") == "2026-12-15"


def test_events_worth_flagging():
    r = run(JS, "wnEvents({last_px:110,chg_1d:-0.045,perf_1w:0.02,score:58,signal:'Neutre',next_earnings:'2026-12-18'},{px:100,s:61,g:'Positive'},'2026-12-16')")
    assert abs(r["since"] - 0.1) < 1e-9
    kinds = {e["k"]: e for e in r["ev"]}
    assert kinds["move"]["t"] == "jour" and kinds["earn"]["in"] == 2
    # le site n'attribue plus de note ni de verdict technique : aucun évènement de ce type
    assert set(kinds) == {"move", "earn"}


def test_quiet_stock_and_unknown_values():
    r = run(JS, "wnEvents({last_px:null,chg_1d:0.01,perf_1w:null,score:62,score_prev:63,signal:'Positive',signal_prev:'Positive',next_earnings:'2027-03-01'},null,'2026-12-16')")
    assert r == {"since": None, "ev": []}  # pas de cours : n.d., jamais 0


def test_list_merge_follows_the_latest_gesture():
    a, b = "[{id:'A',d:'2026-01-01',px:1},{id:'B',d:'2026-01-01',px:1}]", "[{id:'A',d:'2026-03-01',px:3}]"
    assert [e["id"] for e in run(JS, f"wlMerge({a},{b},{{A:[0,5]}})")] == ["B"]          # retiré
    assert run(JS, f"wlMerge({a},{b},{{A:[9,5]}})")[0] == {"id": "A", "d": "2026-03-01", "px": 3}  # remis : nouvelle date
    r = run(JS, "wlMerge([{id:'A',n:'vieille',nd:'2026-01-01T00:00:00.000Z'}],[],{A:[1780000000001,1780000000000]})")
    assert r[0]["n"] == ""  # une note d'avant le retrait ne revient pas
    assert run(JS, "wlLogMerge({A:[1,9],x:'?'},{A:[4,2],B:[3,0]})") == {"A": [4, 9], "B": [3, 0]}
