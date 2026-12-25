"""Plus aucune note calculée par le site (lettres A-E, notes /100, rang, verdict technique) ; chaque métrique affichée a son « ? »."""
import re

from jsengine import TPL

# Le code de l'application, sans les définitions conservées pour les données (gradeOf, pondérations…)
APP = TPL[TPL.index("/* ============ colonnes ============ */"):]


def test_no_grade_or_score_display():
    for bad in ["gradeBadge(", "sigPill(c.signal", "c.s_technical", "Note fondamentale</option>", "Meilleures notes",
                "Rang <b>", "radar(c)", "scorePerfHTML();", "Notes moyennes", "Note moyenne"]:
        assert bad not in APP, bad
    # aucune colonne ni vue ne repose sur la note
    views = APP[APP.index("const VIEWS = {"):APP.index("/* ============ KPI sectoriels")]
    assert not re.search(r'"(score|pillars|signal|s_\w+)"', views)
    presets = APP[APP.index("const PRESETS = ["):APP.index("];", APP.index("const PRESETS = ["))]
    assert not re.search(r"c\.(score|signal|s_\w+)\b", presets)


def test_every_metric_has_a_definition():
    gl = TPL[TPL.index("const G = {"):TPL.index("function tipHTML")]
    keys = set(re.findall(r"[\s,{](\w+):(?:\{n:|perfG\()", gl))
    # colonnes des vues standard (hors identité de la ligne)
    views = TPL[TPL.index("const VIEWS = {"):TPL.index("/* ============ KPI sectoriels")]
    cols = set(re.findall(r'"(\w+)"', "".join(re.findall(r",\[(.*?)\]\]", views)))) - {"ticker", "sector", "country", "tnote"}
    tt = TPL[TPL.index("function techTable"):TPL.index("function techTable") + 9000]
    used = set(re.findall(r"ktile\(c,'(\w+)'", TPL)) | set(re.findall(r"(?:\badd|\bnum|\bP)\('(\w+)'", tt))
    missing = sorted(k for k in cols | used if k not in keys)
    assert not missing, missing
    # chaque graphique historique et chaque tuile du portefeuille a une définition
    for k in re.findall(r"g:'(h_\w+|pf_\w+)'", TPL) + re.findall(r"'(pf_\w+)'", TPL[TPL.index("const PFQ="):TPL.index("const pfTile=")]):
        assert k in keys, k


def test_help_button_is_clickable_not_only_hover():
    assert "document.addEventListener('click',e=>{const q=e.target.closest('.qi');if(q&&pinTip(q))" in TPL
    assert 'role="button" tabindex="0"' in TPL
    # la définition d'une colonne s'ouvre depuis son titre : survol, clic droit ou appui long ; le clic trie
    assert "$('#tbl thead').addEventListener('contextmenu'" in TPL and '<span class="q">?</span>' not in TPL
