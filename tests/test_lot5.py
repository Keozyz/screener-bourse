"""Lot 5 : transactions des dirigeants (formulaires 4) et positions des grands fonds (13F). Aucun accès réseau."""
import json
import os
import re
from datetime import date

import pytest

import events as EV
import funds13f as F
import insiders as I
import site_build as SB
from jsengine import block, run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = open(os.path.join(ROOT, "template.html"), encoding="utf-8").read()
TODAY = date(2026, 12, 19)
DIR = [("Doe Jane", True, False, False, "")]
BIG = [("Grand Fonds", False, False, True, "")]


def L(acc="0000000001-26-000001", owners=DIR, day="2026-12-01", code="P", n=100, p=50, filed="2026-12-02", form="4", own="D", plan=False, title="Common Stock"):
    return I.line(acc, 1, filed, form, owners, day, code, title, n, p, own, plan)


FORM = """<SEC-DOCUMENT><XML><ownershipDocument><documentType>4</documentType><issuer><issuerCik>0000000001</issuerCik></issuer>
<reportingOwner><reportingOwnerId><rptOwnerName>Doe Jane</rptOwnerName></reportingOwnerId><reportingOwnerRelationship><isDirector>false</isDirector>
<isOfficer>1</isOfficer><officerTitle>CFO</officerTitle></reportingOwnerRelationship></reportingOwner><aff10b5One>1</aff10b5One><nonDerivativeTable>
<nonDerivativeTransaction><securityTitle><value>Common Stock</value></securityTitle><transactionDate><value>2026-12-01</value></transactionDate>
<transactionCoding><transactionCode>S</transactionCode><equitySwapInvolved>0</equitySwapInvolved></transactionCoding><transactionAmounts>
<transactionShares><value>10</value></transactionShares><transactionPricePerShare><value>20.5</value></transactionPricePerShare></transactionAmounts>
<ownershipNature><directOrIndirectOwnership><value>D</value></directOrIndirectOwnership></ownershipNature></nonDerivativeTransaction>
<nonDerivativeTransaction><securityTitle><value>Common Stock</value></securityTitle><transactionDate><value>2026-12-01</value></transactionDate>
<transactionCoding><transactionCode>A</transactionCode></transactionCoding><transactionAmounts><transactionShares><value>99</value></transactionShares>
</transactionAmounts></nonDerivativeTransaction></nonDerivativeTable></ownershipDocument></XML></SEC-DOCUMENT>"""


# ---------------------------------------------------------------- 5.1
def test_form4_keeps_only_market_trades_and_flags_planned_sales():
    r = I.read_form(FORM, "a", "2026-12-02", {1})
    assert len(r) == 1 and (r[0]["k"], r[0]["n"], r[0]["p"], r[0]["pl"], r[0]["off"], r[0]["t"]) == ("S", 10, 20.5, True, True, "CFO")
    assert I.read_form(FORM, "a", "2026-12-02", {2}) == []  # notre société n'est pas l'émetteur
    assert I.read_form("<html>erreur</html>", "a", "2026-12-02", {1}) is None  # illisible : sera relu


def test_only_shares_are_kept():
    assert L(title="Common Stock") and L(title="Class A Common Stock")
    for t in ("6.25% Series D Mandatory Convertible Preferred Stock", "Senior Notes due 2030", "Warrant", "Stock Option"):
        assert L(title=t) is None
    assert L(code="A") is None and L(n=0) is None


def test_lots_of_one_day_are_one_operation():
    ops = I.operations([L(n=100, p=10), L(n=300, p=20)])
    assert len(ops) == 1 and (ops[0]["n"], ops[0]["p"], ops[0]["m"]) == (400, 17.5, 7000)
    ops = I.operations([L(n=100, p=10), L(n=300, p=None)])
    assert ops[0]["m"] is None and ops[0]["p"] is None  # un prix manque : pas de montant inventé


def test_amendment_replaces_the_original():
    ops = I.operations([L(n=100), L(acc="0000000001-26-000009", n=10, filed="2026-12-05", form="4/A")])
    assert [o["n"] for o in ops] == [10]


def test_same_indirect_trade_filed_by_two_holders_counts_once():
    a, b = L(own="I"), L(acc="0000000001-26-000002", own="I", owners=[("Associe B", True, False, False, "")])
    assert len(I.operations([a, b])) == 1
    a, b = L(), L(acc="0000000001-26-000002", owners=[("Autre Admin", True, False, False, "")])
    assert len(I.operations([a, b])) == 2  # deux administrateurs qui détiennent en direct : deux opérations


def test_large_holders_are_not_executives():
    s = I.summary(I.operations([L(owners=BIG, n=10**6), L(acc="0000000001-26-000003", n=100, p=50)]), TODAY)
    assert s["P"][:2] == [1, 5000] and s["bP"][0] == 1
    assert I.recent(I.operations([L(owners=BIG, n=10**6)]), TODAY) is None


def test_window_and_threshold():
    assert I.summary(I.operations([L(day="2025-12-18")]), TODAY) is None  # plus de 12 mois
    assert I.recent(I.operations([L(n=100, p=999)]), TODAY) is None  # moins de 100 000 $
    assert I.recent(I.operations([L(n=2000, p=50)]), TODAY) == [1, 100000, "2026-12-01"]
    assert I.recent(I.operations([L(n=2000, p=50, day="2026-09-01")]), TODAY) is None  # plus de 3 mois


def test_absurd_price_is_dropped():
    o = I.operations([L(n=100, p=500000)])[0]
    assert I.check_price(o, 60)["m"] is None and I.check_price(I.operations([L()])[0], 60)["m"] == 5000


def test_purchases_are_never_hidden_by_sales():
    rows = [L(acc=f"0000000001-26-{i:06d}", owners=[(f"V{i}", True, False, False, "")], code="S") for i in range(100)]
    s = I.summary(I.operations(rows + [L(day="2026-01-05")]), TODAY)
    assert len(s["rows"]) == I.ROWS and s["rows"][-1]["k"] == "P" and s["n"] == 101


def test_quarters_and_dates():
    assert I.quarters(TODAY) == [(2025, 4), (2026, 1), (2026, 2), (2026, 3), (2026, 4)]
    assert I.iso("30-SEP-2026") == "2026-09-30" and I.iso("n/a") is None
    idx = "x\n1|A|4|2026-12-01|edgar/data/1/0000000001-26-000001.txt\n1|A|8-K|2026-12-01|edgar/data/1/z.txt\n2|B|4|2026-12-01|edgar/data/2/y.txt"
    assert list(I.read_index(idx, {1})) == ["0000000001-26-000001"]


# ---------------------------------------------------------------- 5.2
def filing(rows, am="", per="09-30-2026"):
    t = "".join(f"<infoTable><nameOfIssuer>{n}</nameOfIssuer><cusip>{c}</cusip><value>{v}</value><shrsOrPrnAmt><sshPrnamt>{q}</sshPrnamt><sshPrnamtType>{k}</sshPrnamtType>"
                f"</shrsOrPrnAmt>{'<putCall>' + pc + '</putCall>' if pc else ''}</infoTable>" for n, c, v, q, k, pc in rows)
    return (f"<XML><edgarSubmission xmlns='a'><periodOfReport>{per}</periodOfReport><amendmentType>{am}</amendmentType></edgarSubmission></XML>"
            f"<XML><informationTable xmlns='b'>{t}</informationTable></XML>")


def test_13f_ignores_options_and_bonds_and_sums_lines():
    r = F.read_13f(filing([("APPLE INC", "037833100", 100, 10, "SH", ""), ("APPLE INC", "037833100", 50, 5, "SH", ""),
                           ("APPLE INC", "037833100", 999, 99, "SH", "Put"), ("X", "111111111", 7, 7, "PRN", "")]))
    assert r["per"] == "2026-09-30" and r["rows"] == {"037833100": ["APPLE INC", 15, 150]}
    assert F.read_13f("<html>") is None


def test_13f_amendments():
    a, b = F.read_13f(filing([("A", "1" * 9, 10, 1, "SH", "")])), F.read_13f(filing([("B", "2" * 9, 10, 1, "SH", "")], am="NEW HOLDINGS"))
    c = F.read_13f(filing([("C", "3" * 9, 10, 1, "SH", "")], am="RESTATEMENT"))
    assert set(F.merge([a, b])) == {"1" * 9, "2" * 9} and set(F.merge([a, b, c])) == {"3" * 9}


def test_moves_and_splits():
    assert F.move(0, 5) == ("new", None) and F.move(5, 0) == ("out", None) and F.move(1000, 1005)[0] == "eq"
    assert F.move(100, 150) == ("up", .5) and F.move(100, 50) == ("dn", -.5)
    spl = [["2026-07-02", 4.0]]
    assert EV.split_factor(spl, "2026-06-30", "2026-09-30") == 4 and EV.split_factor(spl, "2026-07-02") == 1
    assert F.maybe_split(["n", 100, 1000], ["n", 200, 1000]) and not F.maybe_split(["n", 100, 1000], ["n", 200, 2000])
    assert F.sym("OKEXXXX") == F.sym("OKE") and F.sym("BRK.B") == F.sym("BRK-B")


def test_real_split_is_not_a_move():
    st = store([("APPLE INC", "037833100", 1000, 100, "SH", "")], [("APPLE INC", "037833100", 1000, 400, "SH", "")])
    assert F.attach([dict(AAPL, spl=[["2026-07-02", 4.0]])], st)[0][0]["f13"][0]["m"] == "eq"
    assert F.attach([dict(AAPL)], st)[0][0]["f13"][0]["m"] == "up"


def test_spin_offs_are_not_splits():
    import pandas as pd
    df = pd.DataFrame({"Stock Splits": [0, 4.0, 1.241, 0.333333, 1.5, 1.061]}, index=pd.date_range("2026-01-01", periods=6))
    assert [k for _, k in EV.splits(df)] == [4.0, 0.333333, 1.5]


def test_price_before_a_split_is_kept():
    o = I.operations([L(n=10, p=5000, day="2026-03-01")])[0]
    assert I.check_price(o, 150, [["2026-06-01", 25.0]])["m"] == 50000 and I.check_price(o, 150)["m"] is None


def store(rows0, rows1, k="berkshire"):
    raw = {"a0": F.read_13f(filing(rows0, per="06-30-2026")), "a1": F.read_13f(filing(rows1))}
    return {"raw": raw, "meta": {k: {"per": ["2026-09-30", "2026-06-30"], "acc": {"2026-09-30": ["a1"], "2026-06-30": ["a0"]}, "filed": {"2026-09-30": "2026-11-14"}}},
            "cusips": {"037833100": ["20260901", "AAPL", "APPLE"], "999999999": ["20260901", "ZZZ", "AUTRE"]}}


AAPL = {"id": "AAPL", "index": "SP500", "last_px": 10}


def test_company_and_fund_views_agree():
    st = store([("APPLE INC", "037833100", 1000, 100, "SH", "")], [("APPLE INC", "037833100", 500, 50, "SH", ""), ("AUTRE", "999999999", 500, 5, "SH", "")])
    comps, lst, pages, cov = F.attach([dict(AAPL)], st)
    assert comps[0]["nf"] == 1 and comps[0]["f13"][0]["m"] == "dn" and comps[0]["f13"][0]["w"] == .5
    assert lst[0]["np"] == 2 and [r["n"] for r in pages["berkshire"]["new"]] == ["Autre"] and cov["val"] == .5
    assert "037833100" not in json.dumps([comps, lst, pages])  # les codes CUSIP ne sont pas publiés


def test_fund_reporting_in_thousands():
    cu = {str(i) * 9: ("", f"T{i}", "") for i in range(1, 5)}
    px = {f"T{i}": 100 for i in range(1, 5)}
    assert F.units({c: ["n", 1000, 100] for c in cu}, cu, px) == 1000 and F.units({c: ["n", 1000, 100000] for c in cu}, cu, px) == 1


def test_fund_list_is_complete_and_unique():
    L = F.funds()
    assert len(L) == 22 and len({f["cik"] for f in L}) == 22 and len({f["k"] for f in L}) == 22


# ---------------------------------------------------------------- page
def test_heavy_data_is_loaded_on_demand():
    main, det = SB.split_payload({"companies": [dict(AAPL, ins={"n": 1}, f13=[1], nf=1)], "funds": [{"k": "a"}], "fpages": {"a": {}}})
    assert "ins" not in main["companies"][0] and "f13" not in main["companies"][0] and "fpages" not in main and main["companies"][0]["nf"] == 1
    assert det["__funds__"] == {"a": {}} and det["AAPL"]["ins"] == {"n": 1}


def test_sec_links_are_built_from_checked_parts():
    js = block("OWN")
    assert run(js, "secDoc(320193,'0001140361-26-048649')") == "https://www.sec.gov/Archives/edgar/data/320193/000114036126048649/0001140361-26-048649-index.htm"
    assert run(js, "[secDoc(1,'javascript:alert(1)'),secDoc('x','0001140361-26-048649')]") == ["", ""]


def test_mandatory_notice_and_neutral_words():
    assert TPL.count("jusqu'à 45 jours de décalage") + TPL.count("jusqu\\'à 45 jours de décalage") >= 3
    assert not re.search(r"\b(acheter|vendre|opportunité|top picks)\b", TPL[TPL.index("/*OWN>*/"):TPL.index("/* ============ lot 3 : concurrents,")], re.I)


# ---------------------------------------------------------------- données réelles
@pytest.fixture(scope="module")
def real():
    p = os.path.join(ROOT, "data", "funds13f.json")
    if not os.path.exists(p):
        pytest.skip("aucune collecte locale")
    comps = json.load(open(os.path.join(ROOT, "data", "screener.json"), encoding="utf-8"))["companies"]
    return F.attach(comps, json.load(open(p, encoding="utf-8")))


def test_every_sp500_company_has_a_cusip(real):
    assert real[3]["sp"] == real[3]["nsp"] and len(real[1]) == 22
