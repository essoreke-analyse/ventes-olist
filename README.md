# Ventes, fidélisation et prévision : e-commerce Olist

**Question de gestion.** Où une place de marché en ligne perd-elle du chiffre d'affaires, et pourquoi ses clients ne reviennent-ils pas ? Et quelles ventes attendre dans les deux semaines qui viennent ?

Projet en cours. Cadrage complet dans [`docs/cadrage_projet.md`](docs/cadrage_projet.md).

## Données

*Brazilian E-Commerce Public Dataset by Olist* (Kaggle) : environ 100 000 commandes réelles et anonymisées, de 2016 à 2018, en 9 fichiers reliés. Licence CC BY-NC-SA 4.0. Les fichiers ne sont pas republiés ici : les télécharger sur Kaggle et les placer dans `data/`.

## Avancement

1. **Ingestion et contrôles** (`ingestion/`) : fait. Les 9 fichiers sont contrôlés puis chargés tels quels dans PostgreSQL (schéma `brut`). Rapport dans [`docs/rapport_ingestion.md`](docs/rapport_ingestion.md), constats et décisions dans [`docs/journal_qualite.md`](docs/journal_qualite.md).
2. **Nettoyage et modélisation avec dbt** (`transformation/`) : fait. Couche `staging` (typage, statuts regroupés, indicateurs de qualité), tables finales dans `marts` (commandes, articles, clients avec segment RFM, calendrier avec fériés brésiliens, ventes quotidiennes), 38 tests.
3. **Tableau de bord Power BI** (`powerbi/ventes_olist.pbip`) : fait. Cinq pages connectées à PostgreSQL :
   - **Vue d'ensemble** : 13,5 millions de R$ de ventes, 98 207 commandes, panier moyen de 137 R$ ;
   - **Ventes perdues** : 2 % du chiffre d'affaires, et 62 % des commandes perdues sans aucun article enregistré ;
   - **Livraison et avis** : en retard, la note moyenne tombe de 4,3 à 2,3 sur 5 ;
   - **Clients** : 97 % n'achètent qu'une fois ; après une première livraison en retard, 2,5 % reviennent contre 3,1 % ;
   - **Qualité et méthode** : définitions, contrôles et limites.
4. Prévision des ventes et suivi en direct simulé : à venir.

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
```

Prérequis : Python 3.11 ou plus, PostgreSQL avec une base `olist`.
