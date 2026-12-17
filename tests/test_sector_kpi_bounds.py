"""Bugs : KPI sectoriels impossibles affichés (WSE marge brute 104 %, SRG marge EBITDA 110 %,
INDU-C croissance du CA -190 %, SDF capex / amortissements -2, WSE marge FCF 398 %)."""
import sector_kpi as SK


def test_bornes():
    assert SK.sane("gm_t", 1.043) is None and SK.sane("gm_t", 0.47) == 0.47
    assert SK.sane("ebitdam", 1.105) is None
    assert SK.sane("rev_g", -1.897) is None and SK.sane("rev_g", 3.79) == 3.79
    assert SK.sane("capex_da", -2.0) is None
    assert SK.sane("fcfm_t", 3.978) is None and SK.sane("fcfm_t", -0.5) == -0.5
    assert SK.sane("nd_ebitda", -5.84) == -5.84  # sans borne : inchangé


def test_ligne_et_regle_des_40():
    r = {"k_fcfm_t": 3.978, "k_r40": 4.38, "k_gm_t": 0.6, "k_gm_t_p": 1.2}
    fixed = SK.sane_row(r)
    assert r["k_fcfm_t"] is None and r["k_r40"] is None and r["k_gm_t"] == 0.6 and r["k_gm_t_p"] is None
    assert set(fixed) == {"k_fcfm_t", "k_gm_t_p"}
