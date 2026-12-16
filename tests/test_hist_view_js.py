"""Onglet « Historique & croissance » : vues annuelle / trimestrielle sur 5, 10 ou 20 ans."""
import re

from jsengine import TPL, block, run

NUL = re.search(r"const nul = .*?;.*?\n", TPL).group(0)
JS = NUL + block("HVIEW")
A = "{y:[2015,2016,2017,2018,2019,2020,2021,2022,2023,2024,2025,2026],rev:[1,2,3,4,5,6,7,8,9,10,11,12],end:[]}"
Q = "{end:['2024-03-31','2024-06-30','2024-09-30','2024-12-31','2025-03-31','2025-06-30'],rev:[10,11,12,13,12,null],ni:[1,1,1,1,2,2],gp:[5,5,6,6,6,6]}"


def test_annual_view_keeps_last_n_years():
    assert run(JS, f"hView({A},null,'A',5,x=>x).y") == [2022, 2023, 2024, 2025, 2026]
    assert run(JS, f"hView({A},null,'A',5,x=>x).rev") == [8, 9, 10, 11, 12]
    # 20 ans demandés, 12 disponibles : tout est montré et la disponibilité est signalée
    v = run(JS, f"(v=>[v.y.length,v.avail])(hView({A},null,'A',20,x=>x))")
    assert v == [12, 12]


def test_quarterly_view_and_margins():
    v = run(JS, f"(v=>[v.q,v.y,v.rev,v.gm.map(x=>x===null?null:Math.round(x*100))])(hView({A},{Q},'Q',5,x=>x.slice(0,7)))")
    assert v[0] is True
    assert v[1] == ["2024-03", "2024-06", "2024-09", "2024-12", "2025-03", "2025-06"]
    assert v[2] == [10, 11, 12, 13, 12, None]
    assert v[3] == [50, 45, 50, 46, 50, None]  # pas de marge sans chiffre d'affaires


def test_quarterly_falls_back_to_annual_without_quarters():
    assert run(JS, f"hView({A},{{end:['2025-03-31']}},'Q',5,x=>x).q") is False


def test_year_on_year_quarter_growth():
    r = run(JS, "[qYoYv([10,11,12,13,12],4),qYoYv([10,11,12,13,12],3),qYoYv([0,1,1,1,5],4)]")
    assert round(r[0], 6) == 0.2 and r[1:] == [None, None]


def test_axis_labels_are_thinned_on_long_series():
    labs = run(JS, "hYL(Array.from({length:80},(_,i)=>'q'+i),80)")
    shown = [x for x in labs if x]
    assert labs[-1] == "q79" and 8 <= len(shown) <= 11
    assert run(JS, "hYL([2024,2025],2)") == ["2024", "2025"]
