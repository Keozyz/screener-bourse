"""Lot 4 : univers français, appartenances multiples, éligibilité PEA indicative, rendement du dividende net."""
import json
import os

import pandas as pd
import pytest

import fiscal as FI
import france as FRA
import scoring as S
import seats as SE
from jsengine import TPL, block, run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES = FI.load("retenue_source.json")


# ---------- univers français
def test_parse_official_list():
    page = ("<p>dont la capitalisation boursière dépasse un milliard d’euros mentionnées au I sont les suivantes :</p>"
            "<ul><li>Accor</li><li>L&rsquo;Oréal</li></ul><p>Commentaire renvoyant à ce document :</p><p>X</p>")
    assert FRA.parse(page) == ["Accor", "L’Oréal"]
    assert FRA.parse("<p>page changée</p>") == []


def test_members_falls_back_to_saved_list_and_flags_new_names():
    class R:
        def __init__(self, t): self.text = t
        def raise_for_status(self): pass
    logs = []
    log = lambda *a: logs.append(" ".join(map(str, a)))
    saved = FRA.members(get=lambda *a, **k: R("page changée"), log=log)
    assert len(saved) == 120 and "MC.PA" in saved
    names = list(json.load(open(FRA.FILE))["societes"])[:90] + ["Société Nouvelle"]
    page = "dépasse un milliard d’euros mentionnées au I sont les suivantes :" + "".join(f"<li>{n}</li>" for n in names)
    assert len(FRA.members(get=lambda *a, **k: R(page), log=log)) >= 88
    assert any("Société Nouvelle" in x for x in logs)


def test_merge_no_duplicate():
    u = [{"id": "MC.PA", "index": "STOXX600"}, {"id": "AAPL", "index": "SP500"}]
    out = FRA.merge(u, {"MC.PA": "LVMH", "VIRP.PA": "Virbac"})
    assert [c["id"] for c in out] == ["MC.PA", "AAPL", "VIRP.PA"]
    assert out[0]["ix"] == ["STOXX600", "FR1B"] and out[1]["ix"] == ["SP500"] and out[2]["index"] == "FR1B"


def test_universe_selection_js():
    js = block("IX")
    c = "{index:'STOXX600',ix:['STOXX600','FR1B']}"
    assert run(js, f"[uniOf({c},'FR1B'),uniOf({c},'STOXX600'),uniOf({c},'SP500'),uniOf({{index:'SP500'}},'FR1B')]") == ["FR1B", "STOXX600", "STOXX600", "SP500"]


def test_scores_ranked_within_the_whole_universe():
    from test_scoring import frame
    df = frame(40)
    df["id"] = [f"T{i}" for i in range(40)]
    df["index"] = ["STOXX600"] * 30 + ["FR1B"] * 10
    df["ix"] = [["STOXX600", "FR1B"] if 20 <= i < 30 else [x] for i, x in enumerate(df["index"])]
    out = S.score(df)
    assert list(out["n_index"]) == [30] * 30 + [20] * 10  # les 10 ajouts sont classés parmi les 20 membres
    assert out["score"].notna().all()


# ---------- PEA
def test_pea_rule():
    assert FI.pea("X", "FR", "Industrie", {})[0] is True
    assert FI.pea("X", "NO", "Industrie", {})[0] is True
    for out in ("GB", "CH", "JE", "AU", "US", "BM"):
        assert FI.pea("X", out, "Industrie", {})[0] is False
    assert FI.pea("X", None, "Industrie", {})[0] is None  # jamais deviné
    assert FI.pea("X", "DE", "Immobilier", {})[0] is None


def test_pea_overrides_all_sourced(tmp_path):
    ov = FI.overrides()
    assert ov["LI.PA"]["pea"] is False and all(v["source"].startswith("https://") and v["raison"] for v in ov.values())
    p = tmp_path / "x.csv"
    p.write_text("id,societe,pea,raison,source\nA,A,oui,test,\n")
    with pytest.raises(ValueError):
        FI.overrides(str(p))


def test_no_british_or_swiss_company_marked_pea():
    seats, ov = FI.load("sieges.json"), FI.overrides()
    assert len(seats) > 900
    bad = [k for k, v in seats.items() if v["c"] in ("GB", "CH", "JE", "GG", "IM", "US") and FI.pea(k, v["c"], None, ov)[0]]
    assert bad == []


def test_pea_validated_list():
    """Liste validée le 24 décembre 2026 : badge actif, cinq sociétés dirigées ou imposées hors UE sans badge."""
    assert "pea:true" in TPL.split("const FEATURES=")[1][:400]
    ov, seats = FI.overrides(), FI.load("sieges.json")
    assert all(FI.pea(k, seats[k]["c"], None, ov)[0] is None for k in ("AON", "LIN", "LYB", "PNR", "WTW"))
    assert all(FI.pea(k, seats[k]["c"], None, ov)[0] is True for k in ("MC.PA", "SAP.DE", "ACN", "STMPA.PA"))


def test_sec_state_codes():
    assert [SE.sec_seat(x) for x in ("DE", "L2", "V8", "N0", "N2", "ZZ", "")] == ["US", "IE", "CH", "LR", "LI", None, None]


# ---------- dividende net
def test_every_rate_has_source_and_date():
    for k, v in RULES["pays"].items():
        assert v["verifie"] >= "2026-12-01", k
        assert v["retenue"] is None or v["source_retenue"].startswith("https://"), k
        assert v["convention"] is None or k == "FR" or v["source_convention"].startswith("https://"), k
    assert RULES["pfu"]["source"].startswith("https://")


@pytest.mark.parametrize("iso,after,fr", [
    ("US", 3.4, 2.656),       # 4 % × (1 − 15 %) ; crédit 12,8 % : 4 × (1 − 0,15 − 0,186)
    ("CH", 2.6, 1.856),       # 4 % × (1 − 35 %) ; 4 × (1 − 0,35 − 0,186)
    ("DE", 2.945, 2.201),     # 4 % × (1 − 26,375 %) ; 4 × (1 − 0,26375 − 0,186)
    ("FR", 4.0, 2.744),       # pas de retenue ; 4 × (1 − 0,314)
])
def test_net_yield_by_hand(iso, after, fr):
    r = run(block("TAX"), f"(d=>[d.after*100,d.fr*100])(divNet({{div_yield:.04,txc:'{iso}'}},{json.dumps(FI.compact(RULES))}))")
    assert r == pytest.approx([after, fr], abs=1e-9)


def test_net_yield_absent_when_rate_unknown():
    tax = json.dumps(FI.compact(RULES))
    assert run(block("TAX"), f"[divNet({{div_yield:.04,txc:'JE'}},{tax}),divNet({{div_yield:.04}},{tax}),divNet({{div_yield:0,txc:'US'}},{tax})]") == [None] * 3


def test_tax_country_unknown_when_seat_and_hq_differ():
    assert FI.tax_country("IE", "GB", "") is None and FI.tax_country("GB", "GB", "REIT - Retail") is None
    assert FI.tax_country("US", "US", "REIT - Retail") == "US" and FI.tax_country("DE", "DE", "") == "DE"


def test_displayed_country_follows_the_seat():
    names = {k: v["pays"] for k, v in RULES["pays"].items()}
    f = lambda shown, c, hq, ix="STOXX600", text="": FI.country({"country": shown, "index": ix, "hq": text}, {"c": c, "hq": hq}, names)
    assert f("Pays-Bas", "GB", "GB") == "Royaume-Uni"  # Shell
    assert f("Australie", "JE", "CH") == "Suisse"  # Glencore
    assert f("Royaume-Uni", "JE", "JE") == "Royaume-Uni"  # Man Group
    assert f("Italie", "IT", "US") == "Italie"  # Lottomatica
    assert f("États-Unis", "IE", "IE", "SP500", "Dublin, Ireland") == "Irlande"


def test_exceptional_dividend_not_shown_as_yield():
    import hist_rules as HR
    r = {"div_yield": .24, "shareholder_yield": .25, "last_px": 60.7, "dvh": {"v": [3.0, 3.15, 3.3], "freq": "annuel"}}
    HR.row_rules(r)
    assert r["div_yield"] is None and r["shareholder_yield"] is None
    r = {"div_yield": .0987, "last_px": 36.2, "dvh": {"v": [1.98, 2.03], "freq": "annuel"}}  # Rubis : hausse réelle
    HR.row_rules(r)
    assert r["div_yield"] == .0987


def test_seat_by_name_needs_one_exact_active_match():
    import seats as SE

    class R:
        def __init__(self, names):
            self.names = names

        def raise_for_status(self):
            pass

        def json(self):
            return {"data": [{"id": "L", "attributes": {"entity": {"status": "ACTIVE", "category": "GENERAL", "legalName": {"name": n},
                    "legalAddress": {"country": "IE"}, "headquartersAddress": {"country": "IE"}}}} for n in self.names]}
    ask = lambda q, names: SE.gleif_name(q, get=lambda *a, **k: R(names))
    assert ask("DCC Energy plc", ["DCC ENERGY PUBLIC LIMITED COMPANY", "DCC ENERGY (NI) LIMITED"])["c"] == "IE"
    assert ask("Eaton Corporation", ["EATON CORPORATION", "Eaton Corp"]) is None  # deux réponses : on ne devine pas
    assert ask("Schlumberger", ["Schlumberger Limited"]) is None


def test_reweight_uses_the_pillar_scores_of_the_displayed_universe():
    from jsengine import block, run
    P = ["s_" + k for k in ("valuation", "growth", "profitability", "health", "dividend", "technical")]
    row = lambda i, ix, v: dict({"id": i, "index": ix[0], "ix": ix, "sector": "A"}, **{p: v for p in P})
    big = dict(row("MC", ["STOXX600", "FR1B"], 90), s_ix={"FR1B": [10] * 6})
    out = run(block("REWEIGHT") + "\nconst r=reweight(" + json.dumps([big, row("AF", ["FR1B"], 50)]) + ",{valuation:30,growth:10});", "Object.fromEntries(r)")
    assert out["AF"]["rank"] == 1 and out["MC"]["score_raw"] == 90
