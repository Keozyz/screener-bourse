# ScreenX — S&P 500 · STOXX 600

Tableau de bord des sociétés du S&P 500, du STOXX Europe 600 et de France (plus de 1 Md€) — 1 159 sociétés au
19 décembre 2026 — et de 200 ETF : données financières, KPI, thèmes (MOAT, monopoles, exposition à l'IA…), indicateurs
techniques expliqués, cours et actualités. Aucune note ni recommandation n'est affichée.
Sur le site : actualités toutes les 30 minutes, cartes (variation du jour) toutes les ~10 minutes
pendant les séances, cours et signaux chaque soir de semaine, données financières complètes chaque samedi.
Graphiques des fiches en bougies : quotidiennes jusqu'à 1 an, hebdomadaires sur 2, 5 et 10 ans.

## Ouvrir le screener
Double-cliquez sur `screener.html` (produit par `./run_weekly.sh` ou `update_data.py --single-file` : fonctionne hors connexion, toutes les données sont dedans). Le site en ligne utilise le mode site, plus léger (voir « Fichiers »).

Menu à gauche (repliable avec ☰) : Accueil · Actualités · pour chaque univers : Toutes les actions, Carte du marché, Secteurs,
Sélections, MOAT & thèmes · ETF, Chevauchement, simulateur · Outils (portefeuille, Quoi de neuf, Alertes, comparateur,
calendriers) · Méthodologie. Recherche dans la barre du haut. Survolez un « ? » pour la définition, la formule et la lecture.
Cliquez sur une ligne pour ouvrir la fiche, organisée en onglets : Cours & technique · Activités & ventes · Historique &
croissance · Résultats · Dépenses · Valorisation · Bilan & dividende · KPI sectoriels · Dirigeants & fonds · Profil & MOAT ·
Actualités. « Graphique en temps réel » ouvre TradingView (nécessite internet).
KPI sectoriels : vue « KPI sectoriels » du screener (choisir un secteur) et section dédiée
dans la fiche. Ils sont tirés des comptes trimestriels, retéléchargés automatiquement dès qu'une
société publie un nouveau bilan (filtre « Nouveaux résultats publiés »). Pour les sociétés qui ne
publient pas de comptes trimestriels (publication semestrielle, ex. LVMH), ils sont calculés sur les
comptes annuels et marqués « annuel ».
Boutons en haut : choix de l'indice, devise ($/€), clair/sombre, export CSV.

**Menu de gauche** : deux rubriques, Actions et ETF. Le marché (S&P 500, STOXX 600, France) est un filtre de la liste, de la carte et des secteurs.

**Plein graphique** (bouton de l'onglet Cours & technique) : plus de 50 indicateurs réglables, tous calculés dans la page à partir des bougies
déjà collectées, sans service extérieur. Bloc `TA` et `TAI` de `src/js/indicateurs.js` (formules, réglages, modèles), écran dans
`src/js/plein_graphe.js` ; formules comparées à pandas par `tests/test_plein_graphe.py`. La collecte garde deux ans de séances (`chart.p` :
l'année d'avant) ; tant qu'elle n'a pas tourné, la durée « 2 ans » n'apparaît pas.

## Sur téléphone : appli sur l'écran d'accueil
Ouvrir le site, puis **iPhone** (Safari) : Partager → « Sur l'écran d'accueil » ; **Android** (Chrome) : menu ⋮ →
« Installer l'application » (ou « Ajouter à l'écran d'accueil »). ScreenX s'ouvre alors en plein écran avec son icône ;
le mot de passe reste demandé (cocher « Se souvenir » une fois dans l'appli). Seuls le manifeste (`manifest.webmanifest` :
nom et couleurs) et les icônes (`icons/`) sont publiés en clair ; tout le reste du site reste chiffré.

## Installation (une seule fois, pour la mise à jour des données)
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt

## Mettre à jour les données à la main
    ./run_weekly.sh          # 15-30 min la 1re fois, ~10 min ensuite ; journal dans data/weekly.log

## Mise à jour automatique chaque semaine (samedi 9h00, macOS)
    ./install_weekly.sh

## Fichiers
- `update_data.py`  : collecte (Wikipedia, liste figée `stoxx600.json`, Yahoo Finance), indicateurs, note interne (non affichée)
- `sector_kpi.py`   : KPI propres à chaque secteur (banques, assurances, tech, santé, conso, industrie,
                      matériaux, énergie, services publics, foncières, télécoms, médias)
- `knowledge.py`    : base d'analyse qualitative (MOAT, structures de marché, exposition à l'IA,
                      aristocrates du dividende, thèmes) — modifiable à la main
- `alerts.py`       : faits du jour pour les alertes (lot 7) ; `vapid_keys.py` crée les clés des notifications
- `news.py`         : actualités — flux RSS publics (Fed, BCE, CNBC, MarketWatch, Financial Times,
                      Investing.com, Le Monde, Le Figaro, BFM Business) + actualités par société (Yahoo).
                      Seuls titre, court extrait et lien sont conservés (7 jours) ; l'article se lit chez l'éditeur.
                      `python news.py` (flux) · `python news.py --stocks` (par société)
- `segments.py`     : chiffre d'affaires par produit, division et zone (sociétés américaines, rapports 10-K/10-Q
                      de la SEC) — onglet « Activités & ventes » de la fiche. Cache data/cache/seg/
- `esef.py`         : même ventilation pour les sociétés européennes, lue dans les tableaux de la note
                      sectorielle de leur rapport annuel ESEF (filings.xbrl.org, ISIN -> LEI via GLEIF).
                      Seuls les tableaux qui se somment au CA publié sont retenus. Cache data/cache/esef/
- `kpi_ops.py`      : indicateurs d'activité trimestriels (utilisateurs, abonnés, commandes, livraisons…) lus
                      dans les communiqués de résultats (8-K, pièce 99) des sociétés du S&P 500. Cache data/cache/kpi/
- `history.py`      : historique long des comptes (jusqu'à 11 exercices et 12 trimestres) : API « companyfacts »
                      de la SEC pour les sociétés américaines (BPA ajusté des divisions d'actions), Yahoo Finance
                      sinon — onglets « Historique 10 ans » et « Dépenses ». Cache data/cache/hist/
- `esef_hist.py`    : exercices européens 2019-2021 lus dans les premiers rapports ESEF, pour compléter les
                      4-5 exercices de Yahoo Finance. Téléchargés une seule fois (cache data/cache/esef/hist/)
- `plan_run.py`     : choisit sur GitHub le type de mise à jour (actualités / cours du jour / complète)
- `update_data.py --quick` : cours, signaux et notes du jour sans retélécharger les états financiers
- Sortie : par défaut un **site léger** dans `web/` (`index.html`, `data/main.json` pour l'accueil et les
  listes, `data/charts/<symbole>.json` chargé à l'ouverture d'une fiche). Il s'ouvre via un serveur web :
  `cd web && python3 -m http.server`, puis http://localhost:8000. `--single-file` produit à la place
  l'ancien fichier unique `screener.html` (s'ouvre par double-clic, hors connexion).
- `score_perf.py`   : suivi interne de la note, non affiché — performance ultérieure (1, 3, 6 mois) des quintiles de note,
                      à partir des instantanés de data/history/ (une date de départ par semaine) ;
- `valhist.py`      : PER et VE/EBITDA de chaque exercice publié et écart du multiple actuel à leur moyenne
                      (« décote / prime vs sa moyenne ») ; cours mensuels non ajustés sur 5 ans
- `site_build.py`   : découpage des données et page du mode site
- Adresse partageable : l'adresse de la page (partie après #) suit la vue affichée (page, indice,
  sélection, thème, filtres, vue, tri, fiche ouverte, sociétés comparées) ; « Copier le lien » dans
  Paramètres. Encodage testé par `tests/test_hash_js.py`.
- Comparateur (menu Outils) : 2 à 4 sociétés côte à côte (multiples, croissance, marges, bilan,
  performance en base 100). Ajout par « + » dans les listes ou « ⇄ Comparer » dans une fiche ; sélection
  gardée dans le navigateur. Fonctions de calcul testées par `tests/test_compare_js.py`.
- `encrypt_page.py --site web site` : chiffre chaque fichier du site (GitHub) ;
  `encrypt_page.py screener.html site/index.html` : chiffre le fichier unique
- `src/`            : page du tableau de bord, assemblée par `site_build.template()`. `src/page.html` est le squelette : chaque ligne
                      `/*@@ js/liste.js */` est remplacée par ce fichier, tel quel et dans l'ordre. Styles dans `src/styles/`, code dans
                      `src/js/` (`donnees`, `formats`, `glossaire`, `colonnes`, `filtres`, `liste`, `fiche…`, `portefeuille`, `comptes`,
                      `alertes`, `etf`, `demarrage`…). Tout partage la même portée : un nom ne se déclare qu'une fois.
- `filtres.py`      : valeurs des métriques aux deux dernières séances (`data/table.json`), pour les alertes sur filtre
- `valcurve.py`     : PER et VE/EBITDA mois par mois sur 10 ans, d'après les comptes déjà collectés
- `sources.py`      : date du dernier succès de chaque source, tableau de la page Méthodologie, alerte de retard
- `garde.py`        : compare une collecte complète à la précédente et la refuse en cas de chute anormale
- `screener.html`   : tableau de bord généré
- `data/screener.json` : dernières données · `data/history/` : un instantané par semaine
- `data/cache/`     : états financiers annuels (28 jours), comptes trimestriels (jusqu'au prochain bilan),
                      correspondances ISIN → symboles

La note fondamentale et le rang sont toujours calculés (`WEIGHTS` dans `scoring.py`) et servent au suivi interne ; la page n'affiche
ni note, ni note par pilier, ni curseur de pondération.
- `ratios.py`       : ratios aberrants -> n.d., prochaine date de résultats, bénéfices normalisés des cycliques
- `scoring.py`      : note fondamentale (5 piliers, winsorisation, cycliques) et timing technique (séparé)
- `freshness.py`    : séance attendue par place de cotation, alerte de retard des cours
                      (jours de fermeture calculés par règle pour chaque Bourse européenne : `PLACES`)
- `snapshots.py`    : instantané compact à chaque génération (`data/history/snap_*.json`), comparaison
                      avec l'instantané d'il y a ~7 jours (« Note en hausse », « Nouveaux résultats publiés »)
- `data_provider/`  : accès aux données de marché derrière une interface unique (`base.py`) ;
                      implémentation `yfinance_provider.py` (défaut, `SCREENER_PROVIDER=yfinance`).
                      Pour une autre source : une classe qui hérite de `MarketDataProvider`, enregistrée dans
                      `data_provider/__init__.py` ; le reste du code ne change pas.
- `quality.py`      : rapport qualité à chaque génération (console + page Méthodologie) : remplissage par
                      champ, valeurs aberrantes, incohérences, sociétés en échec, fraîcheur des cours
- `knowledge.py`    : `NO_MOAT` = sociétés évaluées SANS MOAT (les autres absentes de `MOAT` sont « non évaluées »)

## Tests
    .venv/bin/pip install -r requirements-dev.txt
    .venv/bin/python tests/jeu_fictif.py           # clone neuf SEULEMENT : crée des données fictives dans data/ et web/
    .venv/bin/python update_data.py --html-only    # avec vos vraies données : reconstruit seulement la page
    .venv/bin/python -m pytest -q tests            # toute la suite, Chrome compris
    # collecte de test sur quelques symboles, dans un dossier séparé :
    SCREENER_DATA=/tmp/test SCREENER_HTML=/tmp/test/screener.html .venv/bin/python update_data.py --tickers EOG,MU,AZN.L,NESN.SW
Sur GitHub, `.github/workflows/tests.yml` lance toute la suite à chaque envoi et à chaque pull request, avec les données fictives,
sans secret et en lecture seule. Un test ignoré y compte comme un échec.

Les thèmes qualitatifs sont des appréciations analytiques, pas des données de marché.
Outil d'aide à l'analyse, pas un conseil en investissement.

## Filtres, vues et alertes sur seuil

- **Filtres chiffrés** (« Critères ») : métrique, minimum, maximum ; nombre de résultats en direct, médiane de l'univers en repère. Une
  valeur n.d. ne passe pas le filtre. Les métriques sont dans `FM` (`src/js/filtres.js`) et `METRICS` (`filtres.py`), dans le même ordre.
- **Filtres et vues enregistrés** : sur l'appareil et, avec un compte, dans `profiles.saved` ; deux appareils se complètent, la modification
  la plus récente gagne pour un même filtre. Un filtre se partage par l'adresse (`cr`).
- **Alertes** : cours au-dessus ou au-dessous d'un prix, entrée ou sortie d'un filtre. Calculées à la clôture, une seule fois par franchissement.
- **Mise en service** (une fois) : Supabase → SQL Editor → `supabase/filtres.sql` → Run, puis recoller
  `supabase/functions/alertes/index.ts` dans la fonction `alertes`. Avant cela, filtres et vues restent sur l'appareil.
- **Portefeuille → Performance** : gain hors dividendes et dividendes compris, rendement annualisé, mêmes versements placés dans un indice
  (hors dividendes des deux côtés).
- **Valorisation dans le temps** (`valcurve.py`) : comptes connus 45 jours après un trimestre, 90 jours après un exercice ; pas de courbe
  sous 36 mois de données ni si le dernier point s'écarte de plus de 15 % du multiple affiché.
- **Mini-graphiques** : `data/spark.json`, lu après l'affichage de la liste.

## En cas de panne

| Ce que vous voyez | Ce que cela veut dire | Que faire |
|---|---|---|
| E-mail de GitHub « Run failed » sur la mise à jour | Source en retard ou collecte refusée (le site est publié quand même), sinon construction en échec (la dernière version reste en ligne) | Actions → l'exécution → étape en rouge |
| Bandeau « collecte refusée » | `garde.py` a trouvé une chute anormale et gardé les données précédentes | Lire la raison dans le journal de l'exécution (Actions). Panne de la source : attendre, la collecte est retentée. Changement voulu : Run workflow → mode `full` + case `accepter` |
| Source en retard dans Méthodologie | Aucun succès depuis le délai indiqué | Ouvrir la source dans un navigateur. Adresse changée ou flux supprimé : corriger le script nommé dans « Fichiers » |
| Alerte de cours en retard | Yahoo n'a pas donné la dernière séance | Attendre le passage suivant, sinon Run workflow → `quick` |
| Plus aucune mise à jour | Tâches planifiées suspendues après 60 jours sans commit | Actions → le workflow → « Enable workflow » |
| « Impossible de charger les données » | Réseau coupé ou publication en cours | Recharger après quelques minutes ; sinon Run workflow → `news` |
| Mot de passe refusé partout | `PAGE_PASSWORD` ou `PAGE_SALT` a changé | Settings → Secrets : remettre une valeur connue, puis relancer |
| Comptes indisponibles | Projet Supabase en pause ou clé changée | Tableau de bord Supabase → « Restore project » ; vérifier `SUPABASE_URL` et `SUPABASE_ANON_KEY` |
| E-mails de confirmation absents | Brevo : quota ou clé SMTP | Brevo → journaux, puis Supabase → Authentication → SMTP |
| Notifications absentes | Fonction `alertes`, clés ou abonnement | Page Alertes → « Envoyer une alerte de test », puis Supabase → Edge Functions → alertes → Logs |
| Une modification du code a cassé le site | | GitHub → le dernier commit → Revert ; le site se reconstruit au passage suivant |
| Le travail « Tests » échoue | Un test ne passe plus | Ne pas fusionner. Le site en ligne n'est pas touché par ce travail |

**À garder hors de GitHub** : le mot de passe du site et les clés (gestionnaire de mots de passe), et de temps en temps une copie de vos
données (Mon compte → Télécharger mes données).

## Site GitHub
Le workflow `.github/workflows/update.yml` tourne toutes les 30 minutes (bouton « Run workflow »
pour forcer un type de mise à jour). En semaine entre ~7 h et 21 h UTC, chaque exécution en relance
une autre 8 minutes après sa fin (travail « relance ») : les déclenchements programmés de GitHub
sont trop irréguliers pour des cartes en continu. `live.py` y écrit les cours en séance
(`data/live.json`), que la page relit toutes les 5 minutes. GitHub suspend les tâches planifiées d'un dépôt public sans
aucun commit pendant 60 jours : il suffit alors de cliquer « Enable workflow » dans l'onglet Actions.

## Comptes (Supabase) et « Quoi de neuf »

Le bouton **Se connecter** (en haut à droite) et la page **Quoi de neuf** sont prêts. Tant que les deux secrets ci-dessous n'existent pas, le site fonctionne sans compte : la liste reste sur l'appareil.

Mise en service, une seule fois :

1. Créer un projet gratuit sur supabase.com (région Europe, par exemple Paris ou Francfort).
2. **SQL Editor** → coller le contenu de `supabase/schema.sql` → **Run**.
3. **Authentication → URL Configuration** : *Site URL* et *Redirect URLs* = `https://keozyz.github.io/screener-bourse/`.
4. **Authentication → Sign In / Providers → Email** : longueur minimale du mot de passe 10. Le service d'e-mail fourni par Supabase n'envoie qu'aux membres de l'équipe du projet : pour que tout le monde puisse confirmer son adresse et utiliser « Mot de passe oublié », brancher un service SMTP gratuit (Authentication → Emails → SMTP Settings), ou désactiver la confirmation d'e-mail.
5. **Project Settings → API** : copier l'URL du projet et la clé **anon** (ou *publishable*), jamais la clé secrète (*service_role* / *secret*).
6. GitHub → dépôt → Settings → Secrets and variables → Actions : créer `SUPABASE_URL` et `SUPABASE_ANON_KEY`, puis relancer la mise à jour du site.

Le workflow lit la base à chaque exécution pour éviter la mise en pause des projets gratuits inactifs.

Langue mémorisée sur le compte (version anglaise) : dans **SQL Editor**, coller le contenu de `supabase/lang.sql` → **Run**
(une seule fois ; ajoute la colonne `lang` à `profiles`). Sans cette colonne, le choix de langue reste sur l'appareil.

## Lot 2 : expérience utilisateur

- **Téléphone** : barre d'onglets en bas (Accueil, Actions, Recherche, Ma liste, Portefeuille) ; dans une fiche, un glissement
  horizontal change d'onglet.
- **Paramètres → Niveau** : Débutant (vue essentielle, 6 indicateurs clés expliqués ; MACD, Bollinger, Piotroski, Altman et
  KPI sectoriels masqués) ou Avancé. Un nouveau visiteur commence en Débutant ; un visiteur qui avait déjà des réglages reste en Avancé.
- **Graphique** : 1 mois à Max (10 ans en hebdomadaire), curseur à la souris, au doigt et au clavier (← →, Origine, Fin),
  « Comparer à… » l'indice ou une autre société en base 100.
- **Actualités** : filtres Mes sociétés, indice, secteur, pays, type (mots-clés en français et en anglais), regroupement des
  titres quasi identiques, recherche sans accents, filtres dans l'adresse.
- **Paramètres → Devise → Afficher les performances dans ma devise** : variations et graphiques des actions en dollars ou en
  euros convertis au taux EUR/USD de chaque jour (série quotidienne sur 10 ans, même source Yahoo que le taux du jour).
- `data/ext.json` (chiffré comme le reste) : séries longues chargées à la demande (indices en hebdomadaire, EUR/USD).

## Lot 3 : fiche enrichie

- **Concurrents directs** : les 5 capitalisations les plus proches (distance en logarithme) dans la même industrie Yahoo, commune
  aux deux indices ; élargi au secteur, et signalé, s'il y a moins de 3 concurrents.
- **Onglet Résultats** (`events.py`) : 8 dernières publications. États-Unis : dates et heures des formulaires 8-K (rubrique 2.02)
  de la SEC, CA et BPA des comptes déposés. Europe : `publications_eu.json`, dates relevées sur les pages officielles, un lien par date.
  Réaction du cours depuis la dernière clôture avant l'annonce ; rendement anormal = titre moins indice. Heure incertaine : pas de calcul.
- **Pages** Calendrier des résultats (semaine, mois) et Dividendes à venir (30 jours), avec filtres dans l'adresse.
- **Rachats et dilution** : 5 ans au plus, jamais à travers une rupture de périmètre (`break_year`) ni un exercice manquant.
- **Dividendes** : années civiles complètes, aucune croissance à travers une année manquante ou un versement inhabituel.
- **Non branché** : la page Yahoo des résultats passés (consensus, surprise, dates européennes), car les conditions de Yahoo
  interdisent la collecte automatique sans accord écrit. Le consensus n'est donc pas affiché.
- `data/earn_log.json` archive les dates confirmées une fois passées (conservé d'une exécution à l'autre).

## Lot 4 : investisseurs français

- **Univers « France : plus de 1 Md€ »** (`france.py`, `france_fr1b.json`) : liste officielle des sociétés dont le siège est en
  France et qui dépassent un milliard d'euros (BOFiP, BOI-ANNX-000467, Licence ouverte Etalab 2.0), relue à chaque collecte
  complète et republiée par le fisc chaque décembre. Elle ne donne que des noms : un nom nouveau est signalé dans le journal
  (« noms à relier à un symbole ») et s'ajoute à la main dans `france_fr1b.json`. Repère de marché : CAC 40.
- **Une société = une fiche** : `index` est l'univers principal, `ix` la liste des univers. Percentiles et médianes sont
  ceux de l'univers affiché.
- **Sièges** (`seats.py`, `sieges.json`) : registre mondial des LEI (GLEIF, CC0) et SEC, jamais le préfixe de l'ISIN.
  `.venv/bin/python seats.py` ne demande que les sociétés absentes : à lancer après un changement de composition des indices.
- **PEA** (`fiscal.py`, `pea_overrides.csv`) : règle du BOI-RPPM-RCM-40-50-20-20. Règle et liste validées le 24 décembre
  2026 (drapeau `pea` actif). Chaque ligne de `pea_overrides.csv` doit avoir une source, sinon la construction échoue.
- **Dividende net** (`retenue_source.json`, tenu à la main) : retenue prélevée, plafond de la convention, récupération,
  prélèvement forfaitaire, avec source et date. Un taux sans source vaut `null` et rien ne s'affiche. À revérifier chaque
  janvier (tableau du BZSt, notice 2047, service-public.fr).

## Lot 5 : dirigeants et grands fonds (S&P 500)

- **Transactions des dirigeants** (`insiders.py`) : formulaires 4 de la SEC, codes P et S seulement. Trimestres clos : jeux de
  données « Insider Transactions » ; trimestre en cours : index d'EDGAR, puis les formulaires pas encore lus. Les détenteurs de
  plus de 10 % sans fonction dans la société sont comptés à part. Une ligne = une personne, un jour, un sens.
- **Grands fonds** (`funds13f.py`, liste dans `fonds_13f.json`) : deux derniers trimestres des déclarations 13F, rectificatifs
  compris. Le code CUSIP est relié au symbole par les fichiers « Fails-to-Deliver » de la SEC ; il n'est ni affiché ni publié.
  Les divisions d'actions du S&P 500 sont neutralisées (dates et rapports fournis avec les cours, scissions écartées), et les fonds qui déclarent en milliers de dollars sont corrigés.
- **Débit** : 8 requêtes par seconde au plus (limite de la SEC : 10). Ne pas lancer deux collectes SEC en même temps.
- **Europe** : pas de collecte. Les déclarations de l'AMF sont des PDF sans interface documentée : simple lien vers sa base.
- Drapeaux : `insiders` et `funds` dans `FEATURES`.

## Lot 6 : ETF

- **Liste et caractéristiques** (`etf.json`) : 100 ETF cotés aux États-Unis, 100 cotés en Europe. Frais, encours, réplication, éligibilité au
  PEA : relevés à la main dans les documents des émetteurs, avec leur source et leur date. Une donnée introuvable est absente, donc
  masquée. À relire une ou deux fois par an. `twin` : ETF américain qui suit le même indice, dont la composition sert d'estimation.
- **Collecte** (`etf.py`) : cours et dividendes (Yahoo Finance), compositions complètes des fonds américains (formulaires N-PORT de la
  SEC, publiés 2 à 5 mois après leur date), clôtures de fin de mois sur 20 ans de tous les titres (simulateur). Les compositions sont
  gardées en cache ; les séries mensuelles sont relues tous les 6 jours. 8 requêtes par seconde au plus vers la SEC.
- **Cours européens** : la source donne parfois quelques séances dans une autre devise. Elles sont écartées (`mixed`), jamais recalculées.
- **Calculs dans la page** : blocs `ETF` (filtres, chevauchement, transparence) et `SIM` (simulateur) dans `src/js/`, testés par
  `tests/test_lot6.py` sur des exemples calculés à la main. Compositions complètes chargées à la demande (`data/etf/`).
- Drapeaux : `etf`, `etfx` (chevauchement) et `sim` (simulateur) dans `FEATURES`.

## Calculs, prix et portefeuille

- **Cours** : corrigés des divisions d'actions, pas des dividendes (liste, graphiques, cours en séance). La fiche donne en plus la
  performance dividendes réinvestis depuis le 1er janvier et sur un an.
- **Objectifs des analystes** : enregistrés en prix, avec leur date ; le potentiel est recalculé partout au cours affiché.
- **Mise à jour du soir** : capitalisation, multiples, rendements et potentiel sont recalculés au dernier cours depuis les valeurs
  de la dernière collecte complète (clé `base` de `data/latest.json`, jamais publiée). Sans cette clé, ils restent tels quels.
- **Valeurs écartées** : seuils dans `BOUNDS` (`ratios.py`), listés dans la page Méthodologie. Dividende inconnu ≠ dividende nul.
- **Divisions d'actions** : 10 ans (`split_history` dans `update_data.py`), attributions gratuites européennes comprises, scissions
  écartées. Les opérations saisies ne sont jamais modifiées : la correction se fait à l'affichage. La case « déjà corrigé dans la
  saisie » (onglet Opérations, dernière colonne de l'export CSV) la désactive pour une opération.
- **Change** : taux quotidiens sur 10 ans (`fx_daily`, chargés à la demande avec `data/ext.json`). Chaque achat et chaque vente est
  converti au taux de sa date ; un taux inconnu est signalé et remplacé par le taux actuel.
- **Moyennes du portefeuille** : harmonique pour le PER et le PER prévisionnel ; performance = 1 / Σ(poids / (1 + performance)) − 1.
- **Synchronisation** : portefeuille et liste sont fusionnés geste par geste ; un compte modifié entre la lecture et l'écriture est
  relu avant d'être écrit.

## Lot 7 : notes et alertes

- **Notes** : 500 caractères au plus, une par titre de « Ma liste », datée au moment de la dernière modification avec le cours du jour.
  Gardées sur l'appareil et, avec un compte, dans `profiles.watchlist` (`n` texte, `nd` date, `np` cours). Entre deux appareils, la plus
  récente gagne.
- **Faits du jour** (`alerts.py`, `data/alerts.json`, 14 jours) : calculés à chaque construction de la page, sans donnée personnelle.
  Résultats publiés et achats de dirigeants : S&P 500 (dépôts à la SEC). Ailleurs : date de résultats attendue, estimée. Variation du jour
  et moyenne 200 jours : à la clôture. Détachement : deux séances de bourse avant.
- **Règles** : bloc `AL` de `src/js/alertes.js`, recopié à l'identique dans la fonction d'envoi (vérifié par `tests/test_lot7.py`).
- **Envoi** : après la publication, GitHub transmet les faits (`python alerts.py send`) à la fonction Supabase `alertes`, qui choisit les
  destinataires, chiffre et envoie. 5 envois par jour et par personne au plus (la base refuse le sixième), test compris ; le cinquième
  regroupe le reste. Rien pendant les heures de silence (22 h à 8 h par défaut) : l'alerte part au premier passage suivant.
- **Réception** : `sw.js`, publié en clair, sans aucune donnée.
- Drapeaux : `notes`, `alerts` et `push` dans `FEATURES`.

### Mise en service des notifications (à la main, une seule fois)

Les notes et le centre d'alertes fonctionnent sans ces étapes.

1. **SQL** : Supabase → SQL Editor → coller `supabase/alertes.sql` → Run. Puis, dans une nouvelle requête, `supabase/test_rls.sql` → Run :
   le script se termine toujours par une erreur, et elle doit dire « CONTROLES REUSSIS (17 sur 17) ». « ECHEC » : ne pas continuer.
2. **Fonction** : Supabase → Edge Functions → Deploy a new function → Via Editor. Nom : `alertes`. Remplacer tout le code par
   `supabase/functions/alertes/index.ts` → Deploy. Puis, dans les réglages de la fonction, désactiver la vérification du JWT
   (« Verify JWT ») : la fonction contrôle elle-même le mot de passe de GitHub ou la connexion de la personne.
3. **Clés** : dans le Terminal, lancer `.venv/bin/python vapid_keys.py` et suivre les trois étapes affichées. Les deux valeurs secrètes passent
   par le presse-papiers, sans être affichées ni écrites sur le disque.

   | Nom | Supabase (Edge Functions → Secrets) | GitHub (Settings → Secrets and variables → Actions) |
   |---|---|---|
   | `VAPID_PUBLIC_KEY` | oui | oui, onglet **Variables** |
   | `VAPID_PRIVATE_KEY` | oui | **jamais** |
   | `ALERT_SECRET` | oui | oui, onglet **Secrets** (même valeur) |

4. Relancer la mise à jour du site : la clé publique est placée dans la page au chiffrement.

Changer les clés VAPID annule tous les abonnements : chacun doit alors désactiver puis réactiver les notifications.

### Essai sur téléphone

- **Android** : ouvrir le site dans Chrome, se connecter, menu → Alertes → « Activer sur cet appareil » → Autoriser → « Envoyer une alerte de
  test ». Verrouiller l'écran : la notification doit arriver en quelques secondes. La toucher ouvre le site.
- **iPhone** (iOS 16.4 ou plus) : ouvrir le site dans Safari → Partager → Sur l'écran d'accueil. Ouvrir ScreenX **depuis l'icône**, saisir le mot de passe du site,
  se connecter, puis mêmes étapes.
- **Plafond** : envoyer 5 tests, le sixième doit répondre « Plafond de 5 notifications atteint pour aujourd'hui. »
- **Désabonnement** : « Désactiver » sur la page Alertes ; plus rien n'arrive sur cet appareil.
- Rien ne reçoit ? Vérifier les réglages de notification du téléphone, puis Supabase → Edge Functions → alertes → Logs (nombres et codes
  seulement).

## Lot 8 : bilan

- **STOXX 600** : liste figée dans `stoxx600.json` (plus aucun téléchargement chez DWS). À relire quelques fois par an, après les
  révisions trimestrielles de l'indice : ajouter ou retirer une ligne (`id` = symbole Yahoo, `isin`, `name`, `country`), changer
  `date`, puis la date dans la page Méthodologie (`src/js/methodologie.js` ; sa traduction n'a pas à changer).
- **Dépendances** : GitHub installe `requirements-ci.txt` (versions exactes et empreintes sha256). Dependabot propose les mises à
  jour ; `requirements.txt` ne sert qu'à l'installation sur l'ordinateur. Les actions GitHub sont figées par empreinte de commit.
- **Alertes** : une personne en échec ne bloque plus les autres ; un essai raté avant l'envoi ne compte plus dans les 5 du jour ;
  sur un appareil partagé, l'abonnement du compte précédent est annulé à la connexion d'un autre.
- **Sécurité** : `tests/test_lot8.py` ajoute une balise piégée à tous les textes des données et vérifie qu'aucune n'arrive dans la page.
- **Dernière séance vide** : la nuit, l'historique de Yahoo laisse parfois la séance du jour vide. `refresh_stale` la complète avec le
  dernier cours de la même source, seulement si la date et la clôture précédente concordent ; sinon l'alerte de fraîcheur reste.
- **Cours en séance** (`live.py`, `data/live.json`) : relevés toutes les ~10 minutes chez Yahoo et relus par la page toutes les 5 minutes.
  Ils s'affichent dans les cartes, listes, fiches, indices, ETF et portefeuille, avec l'heure du relevé. Alertes, notes, tendances et
  graphiques restent calculés à la clôture.
- **Limite connue** : les KPI sectoriels trimestriels dépendent de Yahoo, qui publie parfois le détail d'un trimestre plusieurs
  semaines après la société.

## Police

IBM Plex Sans (licence SIL OFL 1.1, `fonts/OFL.txt`), fichiers issus de Google Fonts et servis avec le site : aucune requête
vers un tiers. `latin-ext` n'est chargé que pour les lettres d'Europe centrale.

## Version anglaise

**Paramètres → Langue** : Français ou English. À la première visite, la langue suit celle du navigateur (français si le
navigateur est en français, anglais sinon) ; ensuite le choix est mémorisé sur l'appareil et sur le compte.
Le texte d'interface est en français dans `src/` ; les traductions sont dans `i18n/parts/*.json` (texte français →
texte anglais, nombres remplacés par `{0}`, `{1}`…), rassemblées dans `i18n/en.json` par `python i18n/build_en.py`.
Les textes de données (descriptions, analyses, titres d'articles) restent dans leur langue d'origine avec la mention
« texte original en anglais / en français ».

Après un changement de texte : `python i18n/hardcoded.py` liste les phrases françaises sans traduction (0 attendu) ;
`python i18n/harvest.py --lang en` parcourt le site en anglais dans Chrome et liste les textes manquants
(`i18n/missing_en.json`). Les tests `tests/test_i18n.py` vérifient les deux.

## Sécurité

### Appareil partagé et onglets
- Une liste laissée sur l'appareil par un autre compte n'est ajoutée au nouveau qu'après accord ; réglages d'alertes et visites ne passent
  jamais d'un compte à l'autre. Une liste pas encore enregistrée est gardée à part pour son propriétaire.
- Quand le compte change dans un onglet, les autres se rechargent.
- La page n'accepte de connexion qu'avec le projet Supabase du site, et aucune image distante (politique de contenu, `encrypt_page.py`).

### Mot de passe du site
- Le build échoue si `PAGE_PASSWORD` fait moins de 14 caractères : la page chiffrée et son sel sont publics, donc
  n'importe qui peut essayer des mots de passe hors ligne, sans limite. Choisir une phrase d'au moins 4 mots.
  `ALLOW_WEAK_PASSWORD=1` permet un mot de passe court pour un **test local** seulement (ignoré sur GitHub).
- « Se souvenir sur cet appareil » garde la clé d'accès 30 jours au plus ; ensuite le mot de passe est redemandé.
  Le bouton **Oublier cet appareil** (Paramètres) l'efface tout de suite.
- **Retirer l'accès à quelqu'un qui connaît le mot de passe** : seul un nouveau secret `PAGE_PASSWORD` le bloque.
- **Oublier les appareils mémorisés** : changer la version du sel (variable ou secret `PAGE_SALT`, par exemple `v1` → `v2`),
  puis relancer la mise à jour. Les clés mémorisées deviennent invalides et sont effacées à la visite suivante, mais
  une personne qui connaît le mot de passe peut le saisir à nouveau.
- **Stockage du navigateur** : il est commun à tous les sites publiés sous `keozyz.github.io`. Une page d'un autre dépôt de
  ce compte pourrait donc lire la clé mémorisée, la session et la liste. Avant une ouverture au public, un domaine dédié
  à ScreenX est conseillé.
- Le site refuse de s'afficher à l'intérieur d'un autre site (cadre) : un lien propose de l'ouvrir dans un nouvel onglet.

### Workflow GitHub
- Les actions sont figées sur leur SHA de commit (version en commentaire) ; Dependabot (`.github/dependabot.yml`)
  propose chaque semaine leurs mises à jour.
- Le dépôt est public, ses journaux aussi : aucune étape n'affiche le corps d'une réponse d'un service externe.

### Supabase : liste de contrôle (tableau de bord, à vérifier à la main)
- [ ] **Authentication → Sign In / Providers → Email** : « Confirm email » activé.
- [ ] **Authentication → Attack Protection** : captcha activé, fournisseur « Turnstile by Cloudflare », clé secrète renseignée
      (la clé de site publique est la variable GitHub `SUPABASE_CAPTCHA_SITEKEY`).
- [ ] **Authentication → Attack Protection** : « Prevent use of leaked passwords » (offre payante de Supabase ; sinon le site
      refuse déjà les mots de passe courants et trop simples).
- [ ] **Authentication → Sign In / Providers → Email** : longueur minimale du mot de passe 10, « Secure password change » activé.
- [ ] **Authentication → Rate Limits** : limites par défaut conservées ou abaissées (connexions, inscriptions, e-mails).
- [ ] **Authentication → URL Configuration** : *Site URL* et *Redirect URLs* limitées à `https://keozyz.github.io/screener-bourse/`.

Contrôle automatique (sans clé secrète) : à chaque exécution, le workflow envoie une inscription vide sans jeton captcha ;
elle doit être refusée par le captcha (aucun compte créé, aucun e-mail envoyé). Sinon un avertissement apparaît dans
le journal. Les autres points ne se lisent pas sans la clé d'administration : ils restent à cocher à la main.
