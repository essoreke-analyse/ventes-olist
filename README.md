# Ventes, fidélisation et prévision : e-commerce Olist

**Question de gestion.** Où une place de marché en ligne perd-elle du chiffre d'affaires, et pourquoi ses clients ne reviennent-ils pas ? Et quelles ventes attendre dans les deux semaines qui viennent ?

Chaîne complète, des fichiers bruts à la décision : ingestion contrôlée dans **PostgreSQL**, nettoyage et tests avec **dbt**, tableau de bord **Power BI** en six pages, et **prévision des ventes** en Python avec une validation qui ne regarde jamais l'avenir.

Cadrage complet dans [`docs/cadrage_projet.md`](docs/cadrage_projet.md).

## Ce qu'il faut retenir

- **13,5 millions de R$ de ventes**, 98 207 commandes, panier moyen de 137 R$.
- **Le retard de livraison détruit la satisfaction** : 6,8 % des commandes arrivent après la date promise, et la note moyenne tombe alors de 4,3 à 2,3 sur 5 (62 % d'avis négatifs, contre 9 %).
- **97 % des clients n'achètent qu'une fois.** Après une première livraison en retard, 2,5 % reviennent, contre 3,1 % quand elle arrive à l'heure.
- **Les ventes perdues pèsent 2 % du chiffre d'affaires**, mais pour 62 % des commandes perdues, aucun article n'est enregistré : on ne sait pas ce qui a été perdu.
- **La prévision suit la tendance et le rythme de la semaine, pas les pics** : environ 25 % d'erreur par jour et 23 % par semaine sur des semaines jamais vues. Une simple moyenne mobile fait presque aussi bien : sans données de promotions ou de trafic, un modèle plus complexe n'apporte presque rien.

![Page Livraison et avis](docs/captures/livraison.png)

Pas de Power BI sous la main ? Les six pages du tableau de bord sont visibles en PDF : [ouvrir le PDF](docs/captures/tableau_de_bord.pdf?raw=true).

## Données

*Brazilian E-Commerce Public Dataset by Olist* (Kaggle) : environ 100 000 commandes réelles et anonymisées, de 2016 à 2018, en 9 fichiers reliés. Licence CC BY-NC-SA 4.0. Les fichiers ne sont pas republiés ici : les télécharger sur Kaggle et les placer dans `data/`.

Limites : pas de coût d'achat (donc pas de marge), et un historique court.

## La chaîne de traitement

1. **Ingestion et contrôles** (`ingestion/`). Les 9 fichiers sont contrôlés (colonnes, encodage, doublons, valeurs vides) puis chargés tels quels dans PostgreSQL (schéma `brut`), avec vérification du nombre de lignes. Rapport dans [`docs/rapport_ingestion.md`](docs/rapport_ingestion.md).
2. **Nettoyage et modélisation avec dbt** (`transformation/`). Couche `staging` (typage, statuts regroupés, indicateurs de qualité), tables finales dans `marts` : commandes, articles, clients avec segment RFM, calendrier avec jours fériés brésiliens, ventes quotidiennes. **38 tests** à chaque exécution. Chaque problème trouvé et chaque décision sont consignés dans [`docs/journal_qualite.md`](docs/journal_qualite.md).
3. **Tableau de bord Power BI** (`powerbi/ventes_olist.pbip`), connecté à PostgreSQL, avec des titres qui posent un constat et se recalculent selon les filtres :
   - **Vue d'ensemble** : ventes, commandes, panier moyen, évolution mensuelle ;
   - **Ventes perdues** : annulations et produits indisponibles, par État et par famille ;
   - **Livraison et avis** : retards, délais et effet sur la note ;
   - **Clients** : segments RFM et retour des clients selon leur première expérience ;
   - **Prévision** : réel et prévu jour par jour, fourchette à 80 %, comparaison des modèles ;
   - **Qualité et méthode** : définitions, contrôles et limites.
4. **Prévision des ventes** (`prevision/`). Détail ci-dessous.

## La prévision

**Huit modèles**, du plus simple au plus avancé : naïf (« comme hier »), naïf saisonnier (« comme la semaine dernière »), moyennes mobiles sur 7 et 28 jours, Holt-Winters, ARIMA aux ordres choisis automatiquement par AIC, Prophet avec les jours fériés brésiliens, et LightGBM avec des variables exogènes (jour de la semaine, fériés, Black Friday, fête des mères) et les ventes passées.

**Une validation qui ne triche pas.** Validation croisée temporelle sur 8 fenêtres successives de 14 jours, chacune prévue avec les seules données antérieures :

- les 4 premières (mai à juin 2018) servent à **régler les hyperparamètres** (12 réglages pour LightGBM, 2 pour Prophet et Holt-Winters) et à **choisir le modèle** ;
- les 4 dernières (fin juin au 21 août 2018) ne servent à aucun choix : elles donnent **le score annoncé**.

Métriques : WAPE par jour et par semaine, MASE (comparaison avec « comme la semaine dernière »), MAE, RMSE et biais. Le MAPE est écarté : il est infini les jours sans vente.

**Résultats sur le chiffre d'affaires (semaines de test)**

| Modèle | Erreur par jour (WAPE) | Erreur par semaine | MASE |
|---|---:|---:|---:|
| LightGBM (retenu) | 25,7 % | 23,1 % | 0,94 |
| Moyenne mobile 7 jours | 25,6 % | 20,6 % | 0,94 |
| Holt-Winters | 26,9 % | 24,7 % | 0,99 |
| Naïf saisonnier | 27,3 % | 20,6 % | 1,00 |
| Prophet | 28,7 % | 25,4 % | 1,05 |

Tableaux complets dans [`docs/rapport_prevision.md`](docs/rapport_prevision.md), et toutes les prévisions jour par jour, avec les erreurs et la répartition par famille de produits, dans [`resultats/previsions_ventes.xlsx`](resultats/previsions_ventes.xlsx).

**Lecture honnête**

- **Les scores se dégradent entre la sélection et le test** : on aurait surestimé la qualité du modèle sans semaines de test à part.
- **Le choix du modèle reste fragile** : pour les commandes, Prophet est retenu sur la sélection, mais LightGBM fait mieux sur le test (21 % contre 26 %).
- **La fourchette à 80 % est trop étroite** : sur le test, elle ne contient que 64 % des jours réels pour le chiffre d'affaires. Les pics en sortent.
- **Pourquoi les pics sont manqués** : le modèle n'a ni les promotions, ni les campagnes marketing, ni le trafic du site. En entreprise, c'est la première chose à ajouter, avant de changer d'algorithme.
- **Pas de deep learning** : environ 600 jours d'historique ne suffisent pas à un réseau de neurones, qui apprendrait le bruit.

![Page Prévision](docs/captures/prevision.png)

### Une découverte en cours de route : la fin des données est tronquée

La première version de la prévision annonçait 3 000 R$ de ventes par jour au lieu d'environ 25 000. En remontant la série, on voit que les commandes, stables autour de 250 par jour, **chutent à partir du 22 août 2018 jusqu'à zéro le 30 août**. Ce n'est pas une baisse de l'activité, mais la fin de l'extraction des données. Les modèles apprenaient cette fausse chute. L'analyse s'arrête donc au **21 août 2018**, dernier jour aux données complètes, et la décision est consignée dans le journal de qualité.

## Journal d'exécution

Chaque script raconte ce qu'il fait, étape par étape, au lieu de rester silencieux :

```
2026-12-13 22:48:21 | INFO    | ingestion  |   olist_orders_dataset.csv          99 441 lignes, colonnes conformes, UTF-8
2026-12-13 22:48:21 | WARNING | ingestion  |   avis : 814 doublons sur la clé review_id (traités dans dbt)
2026-12-13 22:49:33 | INFO    | prevision  |   Modèle retenu : Gradient boosting (LightGBM) ; sur le test : WAPE 25,7 % par jour
2026-12-13 22:49:33 | WARNING | prevision  |   L'intervalle est trop étroit sur le test (64,3 % au lieu de 80 %)
```

- **Niveaux** : `INFO` pour le déroulé, `WARNING` pour une anomalie qui n'arrête pas le traitement, `ERROR` pour un échec (avec le détail complet de l'erreur). `NIVEAU_LOG=DEBUG` affiche aussi chaque fenêtre de validation de chaque modèle.
- **Chaque étape est chronométrée**, et chaque lancement se termine par un résumé : succès ou échec, durée, lignes traitées.
- **Un fichier par lancement** dans `logs/` (non publié), pour relire après coup ce qui s'est passé.
- **Une table d'audit** `suivi.executions` dans PostgreSQL : script, début, fin, durée, statut, lignes traitées, message d'erreur et nom du fichier de log.

Code commun dans [`outils/journal.py`](outils/journal.py). dbt garde ses propres journaux dans `transformation/logs/`.

## Installation

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # puis renseigner le mot de passe PostgreSQL dans .env
python ingestion/charger_postgres.py

. .\charger_env.ps1          # rend le contenu de .env visible pour dbt
cd transformation
dbt build --profiles-dir .
cd ..
python prevision/prevoir.py  # environ une minute
```

Puis ouvrir `powerbi/ventes_olist.pbip` dans Power BI Desktop et cliquer sur « Actualiser ».

Prérequis : Python 3.11 ou plus, PostgreSQL avec une base `olist`, Power BI Desktop.

## Prochaine étape

Simulation d'un suivi « en direct » : un script rejouera l'historique jour après jour dans PostgreSQL, et une page Power BI connectée en direct comparera le réel à la prévision au fil de l'eau.
