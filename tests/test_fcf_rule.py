"""Bug : le « freeCashflow » de Yahoo dépassait le flux d'exploitation pour ~120 sociétés
(ex. Costco 19,9 Md$ pour 16,5 Md$ de flux d'exploitation), et des assureurs affichaient
un rendement FCF de 466 %."""
import hist_rules as HR


def _row(**k):
    r = {"mcap": 400e9, "revenue": 270e9, "ev": 390e9, "net_income": 8e9, "rev_growth": 0.08,
         "fin_currency": "USD"}
    r.update(k)
    return r


def test_fcf_superieur_au_flux_exploitation_remplace_par_4_trimestres():
    r = _row(fcf=19.9e9, ocf=16.5e9, fcf_yield=19.9e9 / 400e9)
    hist = {"cur": "USD", "Q": {"fcf": [1e9, 3.162e9, 1.707e9, 2.036e9, 3.246e9]}}
    done = {}
    HR.fcf_rules(r, hist, done)
    assert abs(r["fcf"] - 10.151e9) < 1e6
    assert abs(r["fcf_yield"] - 10.151e9 / 400e9) < 1e-9
    assert "fcf" in done


def test_sans_trimestres_dans_la_meme_devise_devient_nd():
    r = _row(fcf=4.79e9, ocf=3.71e9, fin_currency="USD", fcf_yield=1.07, ev_fcf=2.0)
    HR.fcf_rules(r, {"cur": "GBP", "A": {}}, {})
    assert r["fcf"] is None and r["fcf_yield"] is None and r["ev_fcf"] is None and r["fcf_margin"] is None


def test_rendement_fcf_aberrant_devient_nd():
    r = _row(fcf=-2.1e9, ocf=9.0e9, mcap=3.2e9, fcf_yield=-0.66)
    HR.fcf_rules(r, None, {})
    assert r["fcf"] is None and r["fcf_yield"] is None and r["rule40"] is None


def test_fcf_coherent_inchange():
    r = _row(fcf=105e9, ocf=118e9, fcf_yield=105e9 / 400e9)
    HR.fcf_rules(r, None, {})
    assert r["fcf"] == 105e9
