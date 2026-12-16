# Equity Screener — S&P 500 · STOXX 600

Tableau de bord visuel des ~1 100 sociétés du S&P 500 et du STOXX Europe 600 :
données financières, KPI, notes par pilier, thèmes (MOAT, monopoles, exposition à l'IA…),
et signaux d'analyse technique expliqués. Aucun cours n'est affiché. Mise à jour hebdomadaire.

## Ouvrir le screener
Double-cliquez sur `screener.html` (fonctionne hors connexion, toutes les données sont dedans).

Onglets : Screener (filtres, 9 vues, 15 filtres rapides) · Thèmes · Carte du marché ·
Secteurs · Méthodologie & glossaire. Survolez un « ? » pour la définition, la formule
et la lecture de chaque indicateur. Cliquez sur une ligne pour ouvrir la fiche société.
Dans la fiche : graphique sur 1 an (cours, MM50, MM200, Bollinger, volumes, RSI, MACD),
recalculé à chaque collecte et lisible hors connexion, plus un bouton « Graphique en temps réel »
(TradingView, nécessite internet).
KPI sectoriels : vue « KPI sectoriels » du screener (choisir un secteur) et section dédiée
dans la fiche. Ils sont tirés des comptes trimestriels, retéléchargés automatiquement dès qu'une
société publie un nouveau bilan (filtre « Nouveaux résultats publiés »). Pour les sociétés qui ne
publient pas de comptes trimestriels (publication semestrielle, ex. LVMH), ils sont calculés sur les
comptes annuels et marqués « annuel ».
Boutons en haut : choix de l'indice, devise ($/€), clair/sombre, export CSV.

## Installation (une seule fois, pour la mise à jour des données)
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt

## Mettre à jour les données à la main
    ./run_weekly.sh          # 15-30 min la 1re fois, ~10 min ensuite ; journal dans data/weekly.log

## Mise à jour automatique chaque semaine (samedi 9h00, macOS)
    ./install_weekly.sh

## Fichiers
- `update_data.py`  : collecte (Wikipedia, composition ETF Xtrackers STOXX 600, Yahoo Finance), indicateurs, notes
- `sector_kpi.py`   : KPI propres à chaque secteur (banques, assurances, tech, santé, conso, industrie,
                      matériaux, énergie, services publics, foncières, télécoms, médias)
- `knowledge.py`    : base d'analyse qualitative (MOAT, structures de marché, exposition à l'IA,
                      aristocrates du dividende, thèmes) — modifiable à la main
- `template.html`   : modèle du tableau de bord
- `screener.html`   : tableau de bord généré
- `data/screener.json` : dernières données · `data/history/` : un instantané par semaine
- `data/cache/`     : états financiers annuels (28 jours), comptes trimestriels (jusqu'au prochain bilan),
                      correspondances ISIN → symboles

Pondérations des piliers : variable `WEIGHTS` dans `update_data.py`.
Les thèmes qualitatifs sont des appréciations analytiques, pas des données de marché.
Outil d'aide à l'analyse, pas un conseil en investissement.
