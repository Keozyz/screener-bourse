"""C4 / C5 : stockage local bloqué et liens partagés piégés ne doivent jamais casser la page."""
import re

from jsengine import TPL, block, run

STORE = block("STORE")
APP = TPL[TPL.index("const DATA = /*__DATA__*/null;"):]


def blocked(kind):
    """window factice dont localStorage lève une exception (accès ou appel)."""
    if kind == "getter":
        return "var window={}; Object.defineProperty(window,'localStorage',{get(){throw new Error('SecurityError')}});"
    return ("var window={localStorage:{getItem(){throw new Error('x')},setItem(){throw new Error('QuotaExceeded')},"
            "removeItem(){throw new Error('x')}}};")


def test_store_survives_blocked_storage_with_memory_fallback():
    for kind in ("getter", "methods"):
        js = blocked(kind) + STORE + "store.set('ccy','EUR'); var a=store.get('ccy'); store.remove('ccy');"
        assert run(js, "[a, store.get('ccy'), store.get('absent')]") == ["EUR", None, None]


def test_store_uses_real_storage_when_available():
    js = ("var m={};var window={localStorage:{getItem(k){return k in m?m[k]:null},setItem(k,v){m[k]=v},"
          "removeItem(k){delete m[k]}}};" + STORE + "store.set('theme','dark');")
    assert run(js, "[m.theme, store.get('theme')]") == ["dark", "dark"]


def test_pick_validates_values_read_from_storage():
    js = "var window={};" + STORE
    assert run(js, "[pick('EUR',['USD','EUR'],'USD'), pick('GBP',['USD','EUR'],'USD'), pick(null,['light','dark'],'')]") \
        == ["EUR", "USD", ""]


def test_no_raw_localstorage_outside_store():
    rest = TPL.replace(STORE, "")
    assert not re.search(r"\blocalStorage\.", rest), "accès direct à localStorage hors du module store"


def test_state_init_validates_stored_values():
    assert "ccy:pick(store.get('ccy'),['USD','EUR'],'USD')" in APP
    assert "pick(store.get('theme'),['light','dark']" in APP


def test_url_driven_lookups_are_own_property_checks():
    # C5 : #t=list&s=__proto__, v=__proto__, th=__proto__&s=constructor&v=toString
    for bad in ("COL[o.sort]", "VIEWS[o.view]", "TBYID[o.theme]", "BYID[o.fiche]"):
        assert bad not in APP, bad
    for good in ("own(COL,o.sort)", "own(VIEWS,o.view)", "own(TBYID,o.theme)", "own(BYID,o.fiche)"):
        assert good in APP, good
    assert "Object.assign(Object.create(null), Object.fromEntries(ALL.map" in APP


def test_own_rejects_prototype_keys():
    own = re.search(r"const own = .*?;\n", TPL).group(0)
    js = own + "var COL={score:1};"
    assert run(js, "['__proto__','constructor','toString','score'].map(k=>own(COL,k))") == [False, False, False, True]


def test_old_signal_labels_normalised_on_load():
    m = re.search(r"const SIG_OLD = .*?;\n", TPL).group(0) + re.search(r"const own = .*?;\n", TPL).group(0) \
        + re.search(r"const normSig = .*?;\n", TPL).group(0)
    assert run(m, "['Achat fort','Vente','Neutre','Très positive',null].map(normSig)") == \
        ["Très positive", "Négative", "Neutre", "Très positive", None]
    assert "ALL.forEach(c=>{c.signal=normSig(c.signal);" in APP
