"""Bugs de données : marge brute inférieure à la marge opérationnelle (ABF, ERIE) ;
détention institutionnelle > 100 % (17 sociétés). Valeur douteuse -> n.d."""
import ratios as RT


def test_marge_brute_inferieure_a_la_marge_operationnelle():
    r = {"gross_margin": 0.0697, "op_margin": 0.0744}
    assert "gross_margin" in RT.sanitize_row(r) and r["gross_margin"] is None and r["op_margin"] == 0.0744


def test_marges_coherentes_inchangees():
    r = {"gross_margin": 0.46, "op_margin": 0.31}
    RT.sanitize_row(r)
    assert r["gross_margin"] == 0.46


def test_institutions_plus_de_100_pourcent():
    r = {"institutions": 1.19}
    RT.sanitize_row(r)
    assert r["institutions"] is None
    r = {"institutions": 0.92}
    RT.sanitize_row(r)
    assert r["institutions"] == 0.92
