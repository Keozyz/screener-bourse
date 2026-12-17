"""KPI spécifiques à chaque secteur, calculés sur les comptes trimestriels
(ou annuels pour les sociétés qui ne publient pas de comptes trimestriels).

Les comptes trimestriels sont mis en cache et ne sont retéléchargés que lorsqu'une
société publie un nouveau bilan (champ `mostRecentQuarter` de Yahoo plus récent que
le cache), ou au plus tard tous les 100 jours. Les KPI sont donc mis à jour à chaque
publication de résultats.
"""
import json
import math
import os
import time
from datetime import datetime, timezone

from data_provider import get_provider

Q_TTL_DAYS = 100        # sécurité : on retélécharge au moins tous les 100 jours
Q_LAG_RETRY_DAYS = 6    # Yahoo publie parfois les comptes quelques jours après la date du trimestre

# --------------------------------------------------------------------- lignes Yahoo
INC = {
    "rev": ["Total Revenue", "Operating Revenue"],
    "cogs": ["Cost Of Revenue", "Reconciled Cost Of Revenue"],
    "gp": ["Gross Profit"],
    "opinc": ["Operating Income", "Total Operating Income As Reported"],
    "ebit": ["EBIT"],
    "ebitda": ["EBITDA", "Normalized EBITDA"],
    "ni": ["Net Income Common Stockholders", "Net Income"],
    "pretax": ["Pretax Income"],
    "rd": ["Research And Development"],
    "sga": ["Selling General And Administration"],
    "interest": ["Interest Expense", "Interest Expense Non Operating"],
    "nii": ["Net Interest Income"],
    "prov": ["Credit Losses Provision", "Provision For Doubtful Accounts", "Provision For Loan Lease And Other Losses"],
    "da_i": ["Reconciled Depreciation", "Depreciation And Amortization In Income Statement"],
}
BS = {
    "assets": ["Total Assets"],
    "eq": ["Stockholders Equity", "Common Stock Equity"],
    "tbv": ["Tangible Book Value"],
    "debt": ["Total Debt"],
    "cash": ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"],
    "inv": ["Inventory"],
    "ar": ["Accounts Receivable", "Receivables"],
    "ap": ["Accounts Payable", "Payables"],
    "defrev": ["Current Deferred Revenue", "Current Deferred Liabilities"],
}
CF = {
    "ocf": ["Operating Cash Flow"],
    "capex": ["Capital Expenditure"],
    "fcf": ["Free Cash Flow"],
    "div": ["Cash Dividends Paid", "Common Stock Dividend Paid"],
    "buyback": ["Repurchase Of Capital Stock", "Common Stock Payments"],
    "sbc": ["Stock Based Compensation"],
    "da": ["Depreciation And Amortization", "Depreciation Amortization Depletion"],
}

# --------------------------------------------------------------------- définitions
# fmt : pct (ratio → %), pt (écart en points), x (multiple), d (jours), y (années)
KPI = {
    "roe_t": dict(n="ROE (12 mois glissants)", fmt="pct", dir=1, f="Bénéfice net 4 derniers trimestres / fonds propres moyens",
                  d="Rentabilité des fonds propres, recalculée à chaque trimestre.", r="Banques : > 12 % très bon, < 8 % faible. Assurances : > 12 % bon."),
    "roa_t": dict(n="ROA (12 mois glissants)", fmt="pct", dir=1, f="Bénéfice net 12 mois / total actif",
                  d="Rentabilité de l'ensemble du bilan.", r="Banques : > 1,2 % excellent, ~1 % bon, < 0,7 % faible."),
    "eff": dict(n="Coefficient d'exploitation", fmt="pct", dir=-1, f="(Produit net bancaire − résultat avant impôt − provisions) / produit net bancaire",
                d="Part des revenus absorbée par les frais de fonctionnement (salaires, informatique, agences).", r="< 55 % : banque très efficace ; 55-65 % : correct ; > 70 % : lourde."),
    "nii_g": dict(n="Croissance de la marge d'intérêts", fmt="pct", dir=1, f="Marge nette d'intérêts du trimestre / même trimestre N-1 − 1",
                  d="Évolution du revenu tiré de l'écart entre taux des crédits et coût des dépôts.", r="Positif : la banque profite des taux ; négatif : compression des marges."),
    "prov": dict(n="Coût du risque (proxy)", fmt="pct", dir=-1, f="Provisions pour pertes sur crédits 12 mois / revenus 12 mois",
                 d="Part des revenus mise de côté pour couvrir les défauts de paiement.", r="< 5 % : portefeuille sain ; > 15 % : dégradation du crédit."),
    "eq_assets": dict(n="Fonds propres / actif", fmt="pct", dir=1, f="Capitaux propres / total actif",
                      d="Coussin de solvabilité (approximation simple du ratio de levier réglementaire).", r="> 8 % : solide ; < 5 % : très levier."),
    "p_tbv": dict(n="Cours / actif net tangible", fmt="x", dir=-1, f="Capitalisation / (fonds propres − incorporels)",
                  d="Référence de valorisation des banques.", r="< 1× : décote (marché sceptique) ; 1-2× : normal ; > 2,5× : banque de très grande qualité ou chère."),
    "cost_rev": dict(n="Ratio charges / revenus", fmt="pct", dir=-1, f="(Revenus 12 mois − résultat avant impôt) / revenus",
                     d="Pour les assureurs : sinistres + frais rapportés aux revenus (proxy du ratio combiné, inclut le résultat financier).", r="Plus bas = souscription plus rentable ; < 90 % : très bon."),
    "bv_g": dict(n="Croissance de l'actif net", fmt="pct", dir=1, f="Fonds propres / fonds propres il y a 4 trimestres − 1",
                 d="Création de valeur comptable par action sur 1 an, mesure clé pour les assureurs.", r="> 10 % : forte création de valeur."),
    "p_b_t": dict(n="Cours / actif net", fmt="x", dir=-1, f="Capitalisation / fonds propres (dernier bilan)",
                  d="Valorisation rapportée aux fonds propres du dernier trimestre.", r="À rapprocher du ROE : un ROE élevé justifie un P/B élevé."),
    "rev_g": dict(n="Croissance du CA (trimestre, sur 1 an)", fmt="pct", dir=1, f="CA du dernier trimestre / même trimestre N-1 − 1",
                  d="Croissance publiée au dernier bilan, sans effet de saisonnalité.", r="Compare à la croissance des trimestres précédents pour voir l'accélération."),
    "opm_t": dict(n="Marge opérationnelle (12 mois)", fmt="pct", dir=1, f="Résultat opérationnel 4 trimestres / CA 4 trimestres",
                  d="Rentabilité de l'activité, sur les 4 derniers trimestres publiés.", r="Une hausse trimestre après trimestre = levier opérationnel."),
    "gm_t": dict(n="Marge brute (12 mois)", fmt="pct", dir=1, f="Marge brute 4 trimestres / CA 4 trimestres",
                 d="Pouvoir de prix et coût des produits.", r="Logiciel > 70 %, matériel 35-60 %, distribution 20-35 %."),
    "gm_d": dict(n="Évolution de la marge brute", fmt="pt", dir=1, f="Marge brute du trimestre − marge brute du même trimestre N-1",
                 d="Les entreprises de consommation qui augmentent leurs prix sans perdre de volumes voient leur marge brute monter.", r="Positif = pouvoir de prix ou baisse des coûts ; négatif = promotions ou inflation des coûts non répercutée."),
    "fcfm_t": dict(n="Marge FCF (12 mois)", fmt="pct", dir=1, f="Free cash-flow 4 trimestres / CA 4 trimestres",
                   d="Part du CA transformée en cash disponible.", r="> 20 % : modèle très générateur de cash."),
    "ebitdam": dict(n="Marge EBITDA (12 mois)", fmt="pct", dir=1, f="EBITDA 4 trimestres / CA 4 trimestres",
                    d="Rentabilité avant amortissements, référence des secteurs capitalistiques (télécoms, énergie, matériaux, services publics).", r="À comparer entre pairs du même sous-secteur."),
    "r40": dict(n="Règle des 40", fmt="pct", dir=1, f="Croissance du CA (trimestre, 1 an) + marge FCF 12 mois",
                d="Équilibre croissance / rentabilité des sociétés technologiques.", r="≥ 40 % : excellent ; < 20 % : ni assez de croissance ni assez de rentabilité."),
    "rd": dict(n="Intensité R&D", fmt="pct", dir=0, f="R&D 4 trimestres / CA 4 trimestres",
               d="Effort d'innovation.", r="Tech et pharma : 15-25 % typique. Une baisse peut gonfler les marges à court terme au détriment du futur."),
    "sbc": dict(n="Rémunération en actions / CA", fmt="pct", dir=-1, f="Stock-based compensation 4 trimestres / CA",
                d="Coût réel mais non décaissé, qui dilue les actionnaires.", r="< 5 % : modéré ; > 15 % : dilution importante."),
    "defrev_g": dict(n="Croissance des revenus différés", fmt="pct", dir=1, f="Revenus différés / revenus différés il y a 4 trimestres − 1",
                     d="Abonnements facturés mais pas encore reconnus : indicateur avancé du CA futur des éditeurs de logiciels.", r="Croissance supérieure à celle du CA = accélération à venir."),
    "sga": dict(n="Frais commerciaux & généraux / CA", fmt="pct", dir=-1, f="SG&A 4 trimestres / CA 4 trimestres",
                d="Poids de la structure commerciale et administrative.", r="Une baisse avec un CA en hausse = économies d'échelle."),
    "runway": dict(n="Autonomie financière", fmt="y", dir=1, f="Trésorerie / consommation de cash annuelle (si FCF négatif)",
                   d="Pour les sociétés qui brûlent du cash (biotech) : années avant de devoir lever des fonds.", r="< 2 ans : risque d'augmentation de capital dilutive."),
    "inv_turn": dict(n="Rotation des stocks", fmt="x", dir=1, f="Coût des ventes 12 mois / stocks",
                     d="Nombre de fois où le stock est vendu dans l'année.", r="Plus élevé = moins de capital immobilisé, moins de risque de démarque."),
    "dio": dict(n="Jours de stock", fmt="d", dir=-1, f="365 × stocks / coût des ventes 12 mois",
                d="Nombre de jours de ventes en stock.", r="Une hausse rapide peut annoncer des promotions (baisse de marge)."),
    "dso": dict(n="Délai de paiement clients", fmt="d", dir=-1, f="365 × créances clients / CA 12 mois",
                d="Nombre de jours moyen pour être payé.", r="Une hausse peut signaler des clients en difficulté ou des ventes forcées."),
    "ccc": dict(n="Cycle de conversion du cash", fmt="d", dir=-1, f="Jours de stock + délai clients − délai fournisseurs",
                d="Nombre de jours entre le paiement des fournisseurs et l'encaissement des clients.", r="Négatif = les fournisseurs financent l'activité (ex. grande distribution, Amazon)."),
    "asset_turn": dict(n="Rotation de l'actif", fmt="x", dir=1, f="CA 12 mois / total actif",
                       d="Efficacité de l'utilisation des actifs.", r="Industrie : > 0,8× correct ; à comparer entre pairs."),
    "capex_s": dict(n="Investissements / CA", fmt="pct", dir=0, f="Capex 12 mois / CA 12 mois",
                    d="Intensité capitalistique.", r="Télécoms 15-20 %, industrie 3-6 %. Une hausse peut préparer la croissance ou peser sur le FCF."),
    "capex_da": dict(n="Investissements / amortissements", fmt="x", dir=0, f="Capex 12 mois / dotations aux amortissements",
                     d="Investit-on plus que l'usure des actifs ?", r="> 1,5× : base d'actifs en forte croissance (services publics : croissance de la base tarifaire) ; < 1× : sous-investissement."),
    "nd_ebitda": dict(n="Dette nette / EBITDA (12 mois)", fmt="x", dir=-1, f="(Dette − trésorerie) au dernier bilan / EBITDA 4 trimestres",
                      d="Levier financier mis à jour à chaque trimestre.", r="< 1,5× : prudent ; 2-3× : normal ; > 4× : élevé (services publics jusqu'à 5-6×)."),
    "reinv": dict(n="Taux de réinvestissement", fmt="pct", dir=0, f="Capex 12 mois / cash-flow opérationnel 12 mois",
                  d="Part du cash réinvestie dans de nouveaux puits ou projets.", r="Énergie : < 50 % = discipline et retour aux actionnaires ; > 80 % = phase d'expansion."),
    "payout_fcf": dict(n="Retour actionnaire / FCF", fmt="pct", dir=-1, f="(Dividendes + rachats) 12 mois / FCF 12 mois",
                       d="Le retour aux actionnaires est-il couvert par le cash généré ?", r="< 100 % : soutenable ; > 120 % : financé par la dette ou la trésorerie."),
    "int_cov": dict(n="Couverture des intérêts (12 mois)", fmt="x", dir=1, f="Résultat opérationnel (EBITDA pour l'immobilier) / charges d'intérêts",
                    d="Capacité à payer les intérêts de la dette.", r="Services publics et foncières : > 3× confortable ; < 2× fragile."),
    "div_ocf": dict(n="Dividendes / cash-flow opérationnel", fmt="pct", dir=-1, f="Dividendes 12 mois / cash-flow opérationnel 12 mois",
                    d="Part du cash d'exploitation versée en dividendes.", r="Services publics : 30-60 % habituel ; > 70 % : peu de marge pour investir."),
    "ffo_m": dict(n="Marge FFO", fmt="pct", dir=1, f="(Résultat net + amortissements) 12 mois / revenus 12 mois",
                  d="FFO (Funds From Operations) : le « bénéfice » de référence des foncières, qui neutralise l'amortissement des immeubles.", r="Calcul simplifié (hors plus-values de cession)."),
    "p_ffo": dict(n="Cours / FFO", fmt="x", dir=-1, f="Capitalisation / FFO 12 mois",
                  d="Le PER des foncières.", r="< 12× : bon marché ; 15-20× : moyen ; > 25× : cher (sauf data centers, tours télécom)."),
    "div_ffo": dict(n="Dividendes / FFO", fmt="pct", dir=-1, f="Dividendes 12 mois / FFO 12 mois",
                    d="Taux de distribution réel d'une foncière.", r="< 80 % : dividende couvert ; > 100 % : non couvert."),
    "ltv": dict(n="Loan-to-value (proxy)", fmt="pct", dir=-1, f="Dette / total actif",
                d="Endettement rapporté à la valeur comptable des actifs.", r="< 35 % : prudent ; > 50 % : élevé."),
}

GROUPS = {
    "bank": ("Banque", ["roe_t", "roa_t", "eff", "nii_g", "prov", "eq_assets", "p_tbv"]),
    "insur": ("Assurance", ["roe_t", "cost_rev", "bv_g", "rev_g", "p_b_t", "roa_t"]),
    "finother": ("Services financiers", ["roe_t", "opm_t", "rev_g", "fcfm_t", "p_b_t"]),
    "tech": ("Technologie", ["r40", "rev_g", "gm_t", "opm_t", "fcfm_t", "rd", "sbc", "defrev_g"]),
    "health": ("Santé", ["rev_g", "gm_t", "opm_t", "rd", "sga", "fcfm_t", "runway"]),
    "consumer": ("Consommation", ["rev_g", "gm_t", "gm_d", "opm_t", "sga", "inv_turn", "dio", "ccc"]),
    "industrial": ("Industrie", ["rev_g", "opm_t", "fcfm_t", "asset_turn", "capex_s", "dso", "ccc"]),
    "materials": ("Matériaux", ["rev_g", "ebitdam", "gm_t", "capex_da", "asset_turn", "nd_ebitda"]),
    "energy": ("Énergie", ["ebitdam", "fcfm_t", "reinv", "payout_fcf", "nd_ebitda", "rev_g"]),
    "utility": ("Services publics", ["ebitdam", "capex_da", "nd_ebitda", "int_cov", "div_ocf", "rev_g"]),
    "reit": ("Immobilier", ["ffo_m", "p_ffo", "div_ffo", "ltv", "int_cov", "rev_g"]),
    "telecom": ("Télécoms", ["ebitdam", "capex_s", "fcfm_t", "nd_ebitda", "rev_g"]),
    "media": ("Médias & internet", ["rev_g", "opm_t", "fcfm_t", "rd", "sbc"]),
}


# Bornes de vraisemblance : hors bornes, la valeur est douteuse et devient None (« n.d. »).
# (WSE : marge brute 104 % ; SRG : marge EBITDA 110 % ; INDU-C : CA -190 % ; SDF : capex / amortissements -2)
BOUNDS = {
    "gm_t": (-1.0, 1.0), "ebitdam": (-5.0, 1.0), "opm_t": (-5.0, 1.0), "ffo_m": (-5.0, 1.0),
    "rev_g": (-1.0, None), "capex_da": (0.0, None), "capex_s": (0.0, None), "sbc": (0.0, None),
    "fcfm_t": (-5.0, 1.0), "rd": (0.0, None), "sga": (0.0, None),
}


def sane(k, v):
    b = BOUNDS.get(k)
    if b is None or not isinstance(v, (int, float)):
        return v
    lo, hi = b
    if (lo is not None and v < lo) or (hi is not None and v > hi):
        return None
    return v


def sane_row(row):
    """Applique les bornes aux KPI sectoriels d'une ligne déjà calculée (y compris la règle de 40 qui en dépend).
    Renvoie la liste des champs annulés."""
    fixed = []
    for k in BOUNDS:
        for suf in ("", "_p"):
            f = "k_" + k + suf
            if row.get(f) is not None and sane(k, row[f]) is None:
                row[f] = None
                fixed.append(f)
                if k in ("fcfm_t", "rev_g"):
                    row["k_r40" + suf] = None
    return fixed


def group_of(sector, industry):
    ind = (industry or "").lower()
    if sector == "Finance":
        if "bank" in ind or "banque" in ind or "thrift" in ind:
            return "bank"
        if ("insur" in ind or "reinsur" in ind) and "broker" not in ind:
            return "insur"
        return "finother"
    if sector == "Communication":
        return "telecom" if "telecom" in ind or "wireless" in ind or "integrated tel" in ind else "media"
    return {"Technologie": "tech", "Santé": "health", "Conso. discrétionnaire": "consumer", "Conso. de base": "consumer",
            "Industrie": "industrial", "Matériaux": "materials", "Énergie": "energy", "Services publics": "utility",
            "Immobilier": "reit"}.get(sector)


# --------------------------------------------------------------------- collecte
def _num(v):
    try:
        v = float(v)
        return None if math.isnan(v) or math.isinf(v) else v
    except (TypeError, ValueError):
        return None


def _extract(df, spec, n=8):
    out = {}
    if df is None or df.empty:
        return out, []
    cols = list(df.columns[:n])
    for k, names in spec.items():
        for nm in names:
            if nm in df.index:
                out[k] = {c.strftime("%Y-%m-%d"): _num(df.loc[nm, c]) for c in cols}
                break
    return out, [c.strftime("%Y-%m-%d") for c in cols]


def fetch_quarterly(sym, mrq, cache_dir):
    """Comptes trimestriels bruts, retéléchargés seulement après une nouvelle publication."""
    path = os.path.join(cache_dir, sym.replace("/", "_") + ".json")
    try:
        with open(path) as fh:
            c = json.load(fh)
    except Exception:
        c = None
    now = time.time()
    if c:
        age = now - c.get("_ts", 0)
        latest = c.get("dates", [None])[0]
        mrq_date = datetime.fromtimestamp(mrq, timezone.utc).strftime("%Y-%m-%d") if mrq else None
        newer = bool(mrq_date and latest and mrq_date > latest)
        if age < Q_TTL_DAYS * 86400 and not (newer and age > (0 if c.get("mrq") != mrq else Q_LAG_RETRY_DAYS * 86400)):
            return c
    for k in range(3):
        try:
            inc, bs, cf = get_provider().quarterly_statements(sym)
            if inc is not None and not inc.empty:
                i, d_i = _extract(inc, INC)
                b, d_b = _extract(bs, BS)
                f, d_f = _extract(cf, CF)
                d = {"_ts": now, "mrq": mrq, "dates": d_i, "dates_bs": d_b, "dates_cf": d_f, "inc": i, "bs": b, "cf": f}
                with open(path, "w") as fh:
                    json.dump(d, fh)
                return d
        except Exception:
            pass
        time.sleep(2 * (k + 1))
    return c


A_TTL_DAYS = 30        # comptes annuels : publiés une fois par an, vérifiés chaque mois
A_EMPTY_RETRY_DAYS = 7


def fetch_annual(sym, cache_dir):
    """Comptes annuels bruts : solution de repli pour les sociétés sans comptes trimestriels
    (sociétés européennes qui ne publient que tous les six mois, ex. LVMH)."""
    path = os.path.join(cache_dir, sym.replace("/", "_") + ".json")
    try:
        with open(path) as fh:
            c = json.load(fh)
    except Exception:
        c = None
    now = time.time()
    if c and now - c.get("_ts", 0) < (A_TTL_DAYS if c.get("dates") else A_EMPTY_RETRY_DAYS) * 86400:
        return c if c.get("dates") else None
    for k in range(3):
        try:
            inc, bs, cf = get_provider().annual_statements(sym)
            if inc is not None and not inc.empty:
                i, d_i = _extract(inc, INC, n=5)
                b, d_b = _extract(bs, BS, n=5)
                f, d_f = _extract(cf, CF, n=5)
                d = {"_ts": now, "freq": "A", "dates": d_i, "dates_bs": d_b, "dates_cf": d_f, "inc": i, "bs": b, "cf": f}
                with open(path, "w") as fh:
                    json.dump(d, fh)
                return d
            break
        except Exception:
            time.sleep(2 * (k + 1))
    if c and c.get("dates"):
        return c
    with open(path, "w") as fh:
        json.dump({"_ts": now, "freq": "A", "dates": []}, fh)
    return None


def has_quarters(raw):
    return bool(raw and raw.get("dates") and raw.get("inc", {}).get("rev"))


# --------------------------------------------------------------------- calcul
def compute(raw, sector, industry, mcap_fc):
    """mcap_fc : capitalisation dans la devise des comptes.
    raw["freq"] == "A" : comptes annuels (1 période = 12 mois) ; sinon trimestriels (4 périodes)."""
    if not raw or not raw.get("dates"):
        return {}
    annual = raw.get("freq") == "A"
    P = 1 if annual else 4   # nombre de périodes dans 12 mois
    grp = group_of(sector, industry)
    dates = raw["dates"]
    # aligne bilan et flux sur les dates du compte de résultat
    def series(block, key):
        d = raw.get(block, {}).get(key) or {}
        return [d.get(x) for x in dates]
    S = {k: series("inc", k) for k in INC}
    S.update({k: series("bs", k) for k in BS})
    S.update({k: series("cf", k) for k in CF})
    nq = len(dates)

    def F(k, i=0):  # flux sur 12 mois finissant à la période i
        v = S[k][i:i + P]
        if len(v) < P or any(x is None for x in v):
            return None
        return sum(v)

    def A(k, i=0):  # valeur absolue d'un flux 12 mois (capex, dividendes… négatifs chez Yahoo)
        v = F(k, i)
        return abs(v) if v is not None else None

    def B(k, i=0):
        return S[k][i] if i < nq else None

    def Q(k, i=0):
        return S[k][i] if i < nq else None

    def div(a, b):
        return a / b if a is not None and b not in (None, 0) else None

    def yoy(a, b):
        return a / b - 1 if a is not None and b not in (None, 0) and b > 0 else None

    def da(i):
        return F("da", i) if F("da", i) is not None else F("da_i", i)

    def kpi(k, i):
        rev = F("rev", i)
        if k == "roe_t":
            e0, e1 = B("eq", i), B("eq", min(i + max(P - 1, 1), nq - 1))
            eq = (e0 + e1) / 2 if e0 is not None and e1 is not None else e0
            return div(F("ni", i), eq) if eq and eq > 0 else None
        if k == "roa_t": return div(F("ni", i), B("assets", i))
        if k == "eff":
            pre, prov = F("pretax", i), F("prov", i)
            return div(rev - pre - (prov or 0), rev) if rev and pre is not None else None
        if k == "nii_g": return yoy(Q("nii", i), Q("nii", i + P))
        if k == "prov": return div(A("prov", i), rev)
        if k == "eq_assets": return div(B("eq", i), B("assets", i))
        if k == "p_tbv":
            tb = B("tbv", i)
            return div(mcap_fc, tb) if i == 0 and tb and tb > 0 else None
        if k == "cost_rev":
            pre = F("pretax", i)
            return div(rev - pre, rev) if rev and pre is not None else None
        if k == "bv_g": return yoy(B("eq", i), B("eq", i + P))
        if k == "p_b_t":
            e = B("eq", i)
            return div(mcap_fc, e) if i == 0 and e and e > 0 else None
        if k == "rev_g": return yoy(Q("rev", i), Q("rev", i + P))
        if k == "opm_t": return div(F("opinc", i), rev)
        if k == "gm_t":
            gp = F("gp", i)
            if gp is None and F("cogs", i) is not None and rev:
                gp = rev - F("cogs", i)
            return div(gp, rev)
        if k == "gm_d":
            a, b = div(Q("gp", i), Q("rev", i)), div(Q("gp", i + P), Q("rev", i + P))
            return a - b if a is not None and b is not None else None
        if k == "fcfm_t":
            fcf = F("fcf", i)
            if fcf is None and F("ocf", i) is not None and F("capex", i) is not None:
                fcf = F("ocf", i) + F("capex", i)
            return div(fcf, rev)
        if k == "ebitdam": return div(F("ebitda", i), rev)
        if k == "r40":
            g, m = sane("rev_g", kpi("rev_g", i)), sane("fcfm_t", kpi("fcfm_t", i))
            return g + m if g is not None and m is not None else None
        if k == "rd": return div(F("rd", i), rev)
        if k == "sbc": return div(F("sbc", i), rev)
        if k == "defrev_g": return yoy(B("defrev", i), B("defrev", i + P))
        if k == "sga": return div(F("sga", i), rev)
        if k == "runway":
            fcf = F("fcf", i)
            return div(B("cash", i), -fcf) if fcf is not None and fcf < 0 else None
        if k == "inv_turn":
            inv = B("inv", i)
            return div(F("cogs", i), inv) if inv and inv > 0 else None
        if k == "dio":
            cogs = F("cogs", i)
            return div(365 * B("inv", i), cogs) if B("inv", i) is not None and cogs and cogs > 0 else None
        if k == "dso": return div(365 * B("ar", i), rev) if B("ar", i) is not None and rev else None
        if k == "ccc":
            cogs = F("cogs", i)
            if None in (B("inv", i), B("ar", i), B("ap", i)) or not cogs or not rev:
                return None
            return 365 * B("inv", i) / cogs + 365 * B("ar", i) / rev - 365 * B("ap", i) / cogs
        if k == "asset_turn": return div(rev, B("assets", i))
        if k == "capex_s": return div(A("capex", i), rev)
        if k == "capex_da": return div(A("capex", i), da(i))
        if k == "nd_ebitda":
            e = F("ebitda", i)
            if B("debt", i) is None or not e or e <= 0:
                return None
            return (B("debt", i) - (B("cash", i) or 0)) / e
        if k == "reinv":
            ocf = F("ocf", i)
            return div(A("capex", i), ocf) if ocf and ocf > 0 else None
        if k == "payout_fcf":
            fcf = F("fcf", i)
            if not fcf or fcf <= 0:
                return None
            return ((A("div", i) or 0) + (A("buyback", i) or 0)) / fcf
        if k == "int_cov":
            num = F("ebitda", i) if grp == "reit" else (F("opinc", i) or F("ebit", i))
            return div(num, A("interest", i)) if A("interest", i) else None
        if k == "div_ocf":
            ocf = F("ocf", i)
            return div(A("div", i), ocf) if ocf and ocf > 0 else None
        if k in ("ffo_m", "p_ffo", "div_ffo"):
            ni, d_ = F("ni", i), da(i)
            ffo = ni + d_ if ni is not None and d_ is not None else None
            if k == "ffo_m": return div(ffo, rev)
            if k == "p_ffo": return div(mcap_fc, ffo) if i == 0 and ffo and ffo > 0 else None
            return div(A("div", i), ffo) if ffo and ffo > 0 else None
        if k == "ltv": return div(B("debt", i), B("assets", i))
        return None

    out = {"sk_group": grp, "sk_last_q": dates[0], "sk_nq": nq, "sk_freq": "A" if annual else "Q"}
    if grp:
        for k in GROUPS[grp][1]:
            for i, suf in ((0, ""), (1, "_p")):
                try:
                    v = kpi(k, i)
                except Exception:
                    v = None
                v = sane(k, v)
                out["k_" + k + suf] = round(v, 4) if isinstance(v, float) else v
    # séries trimestrielles pour la fiche (ancien → récent)
    n = min(nq, 8)
    rev = S["rev"][:n][::-1]
    opm = [div(o, r) if r else None for o, r in zip(S["opinc"][:n][::-1], rev)]
    ds, ni = dates[:n][::-1], S["ni"][:n][::-1]
    while rev and rev[0] is None:   # périodes les plus anciennes sans données (fréquent en annuel)
        ds, rev, ni, opm = ds[1:], rev[1:], ni[1:], opm[1:]
    out["qseries"] = {"dates": ds, "rev": rev, "ni": ni, "opm": opm}
    return out
