"""Comparateur : base 100 du graphique de performance et « meilleure valeur » par ligne (template.html)."""
from jsengine import block, run

JS = block("COMPARE")
DAY = 86400000


def test_chart_points_skip_missing_and_non_positive():
    pts = run(JS, "chartPts({d0:'2026-01-01',dt:[0,1,3,4],c:[10,null,0,12]})")
    t0 = run(JS, "Date.parse('2026-01-01T00:00:00Z')")
    assert pts == [[t0, 10], [t0 + 4 * DAY, 12]]
    assert run(JS, "chartPts(null)") == [] and run(JS, "chartPts({d0:'2026-01-01',dt:[],c:[]})") == []


def test_rebase_starts_at_100_from_first_point_in_window():
    r = run(JS, "rebase(chartPts({d0:'2026-01-01',dt:[0,10,20,30],c:[50,80,100,120]}), Date.parse('2026-01-05T00:00:00Z'))")
    assert [round(v, 6) for _, v in r] == [100, 125, 150]  # base = 80, premier cours dans la fenêtre
    assert run(JS, "rebase([[0,10]],0)") is None  # un seul point : pas de courbe


def test_best_value_per_row():
    assert run(JS, "cmpBest([12,8,null,20],-1)") == [1]     # multiple : le plus bas
    assert run(JS, "cmpBest([0.1,0.3,0.3],1)") == [1, 2]     # ex aequo : tous surlignés
    assert run(JS, "cmpBest([5,5],1)") == []                 # tous égaux : rien
    assert run(JS, "cmpBest([5,null],1)") == []              # une seule valeur : rien
    assert run(JS, "cmpBest([5,7],0)") == []                 # pas de sens : rien
