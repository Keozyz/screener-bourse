"""Bug TE.PA : « Activités & ventes » affichait « December 31, 2024 », « Change » et « % change »
comme des activités (en-têtes de colonnes lus comme des lignes) ; d'autres sociétés avaient des
activités nommées « - » ou « - - »."""
import esef


def _it(names):
    return {"A": {"products": {"names": [[n, n] for n in names], "data": {"2025-12-31": [1.0] * len(names)}},
                  "geo": {"names": [["Europe", "Europe"], ["Americas", "Americas"]], "data": {}}}}


def test_entetes_de_date_et_de_variation_retires():
    out = esef.sanitize_item(_it(["December 31, 2025", "December 31, 2024", "Change", "% change"]))
    assert "products" not in out["A"] and "geo" in out["A"]


def test_libelles_tirets_retires():
    assert "products" not in esef.sanitize_item(_it(["Automobile", "-", "Services de Mobilité"]))["A"]


def test_prefixe_de_date_enleve():
    out = esef.sanitize_item(_it(["December 31, 2025 Project Delivery", "Technology, Products & Services"]))
    assert [a for a, _ in out["A"]["products"]["names"]] == ["Project Delivery", "Technology, Products & Services"]


def test_vraies_activites_conservees():
    names = ["Automobile", "Services de Mobilité", "Mobilize Financial Services"]
    out = esef.sanitize_item(_it(names))
    assert [a for a, _ in out["A"]["products"]["names"]] == names


def test_clean_label_et_bad_label():
    assert esef.clean_label("31 décembre 2025 Europe") == "Europe"
    assert esef.bad_label("% change") and esef.bad_label("") and esef.bad_label("2 024")
    assert not esef.bad_label("Défense et sécurité")
