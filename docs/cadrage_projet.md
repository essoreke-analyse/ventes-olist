# Cadrage : performance commerciale, fidélisation et prévision des ventes

*Version 1, décembre 2026. Projet de portfolio, données Olist (e-commerce, Brésil, 2016-2018).*

## 1. Pour qui, et pour quoi faire

**Utilisateurs.** La direction commerciale d'une place de marché en ligne et son responsable de l'expérience client.

**Usages.**

- **La revue mensuelle des ventes** : où en est le chiffre d'affaires, où se perd-il, quels clients reviennent.
- **Le suivi au quotidien** : les ventes du jour sont-elles dans la fourchette prévue ?

**Question de gestion.** *Où perd-on du chiffre d'affaires, et pourquoi les clients ne reviennent-ils pas ?*

Sous-questions :

1. Quelle part des commandes est annulée ou jamais livrée, et dans quelles catégories, quels États, chez quels vendeurs ?
2. Les retards de livraison font-ils baisser la note des clients ?
3. Les clients mal servis à leur première commande reviennent-ils moins ?
4. Quelles ventes attendre dans les semaines qui viennent, et avec quelle marge d'erreur ?

## 2. Les données

**Source.** *Brazilian E-Commerce Public Dataset by Olist*, publié sur Kaggle par Olist. Licence CC BY-NC-SA 4.0 : usage non commercial, source citée, partage dans les mêmes conditions.

**Contenu.** Environ 100 000 commandes réelles et anonymisées, de septembre 2016 à octobre 2018, réparties en 9 fichiers.

| Fichier | Contenu | Clé |
|---|---|---|
| `olist_orders_dataset` | Commandes : statut, dates d'achat, de validation, d'expédition, de livraison réelle et promise | `order_id` |
| `olist_order_items_dataset` | Lignes de commande : produit, vendeur, prix, frais de port | `order_id` + `order_item_id` |
| `olist_order_payments_dataset` | Paiements : moyen, nombre d'échéances, montant | `order_id` + `payment_sequential` |
| `olist_order_reviews_dataset` | Avis : note de 1 à 5, commentaire, dates | `review_id` |
| `olist_customers_dataset` | Clients : identifiant par commande, identifiant unique, ville, État | `customer_id` |
| `olist_products_dataset` | Produits : catégorie (en portugais), dimensions, poids | `product_id` |
| `olist_sellers_dataset` | Vendeurs : ville, État | `seller_id` |
| `olist_geolocation_dataset` | Codes postaux et coordonnées GPS | aucune clé unique |
| `product_category_name_translation` | Traduction des catégories en anglais | `product_category_name` |

**Limites connues dès le départ.**

- **Pas de coût d'achat, donc pas de marge.** On parlera de chiffre d'affaires et de frais de port, jamais de bénéfice.
- **Historique court** : une vingtaine de mois vraiment exploitables (janvier 2017 à août 2018). Les mois du début et de la fin sont presque vides et seront écartés des calculs de tendance et de la prévision.
- **Données anciennes** : le projet est une analyse rétrospective. Ce qui compte, c'est la démarche.

## 3. Qualité des données et nettoyage

Comme pour le projet accidents, chaque contrôle est écrit dans le code, et chaque problème trouvé est consigné dans `docs/journal_qualite.md` : ce qu'on a trouvé, combien de lignes, ce qu'on a décidé.

**Contrôles à l'ingestion (Python).** Fichiers présents, colonnes attendues, nombre de lignes, types lisibles, encodage.

**Contrôles et nettoyage (dbt).** Les points ci-dessous sont des risques à vérifier, pas des certitudes. Le journal dira ce qu'il en est vraiment.

| Point à vérifier | Traitement prévu |
|---|---|
| Doublons de clés (commandes, avis, produits) | Test `unique` ; règle de dédoublonnage documentée |
| Un même client sous plusieurs `customer_id` | Tout calcul de fidélité se fait sur `customer_unique_id` |
| Dates incohérentes : livraison avant l'achat, livraison manquante pour une commande « livrée » | Test sur l'ordre des dates ; lignes signalées, exclues des calculs de délai |
| Commandes annulées ou indisponibles | Gardées à part : elles forment le « chiffre d'affaires perdu » |
| Écart entre le total payé et la somme prix + frais de port | Contrôle de cohérence avec une tolérance ; écarts consignés |
| Produits sans catégorie ou sans dimensions | Catégorie « Non renseignée » ; pas de suppression |
| Catégories en portugais, traductions manquantes | Table de traduction en français, complétée à la main si besoin |
| Plusieurs avis pour une commande, ou un avis pour plusieurs commandes | Règle explicite : on garde l'avis le plus récent par commande |
| Géolocalisation : plusieurs coordonnées par code postal | Une position moyenne par code postal |
| Valeurs aberrantes (prix, poids, délais extrêmes) | Repérées et signalées, pas supprimées sans raison |

**Restitution.** Une page « Qualité et méthode » dans le tableau de bord résume ces contrôles et leurs résultats.

## 4. Indicateurs

| Indicateur | Définition |
|---|---|
| Chiffre d'affaires | Somme des prix des articles des commandes non annulées, hors frais de port |
| Chiffre d'affaires perdu | Montant payé des commandes annulées ou indisponibles (la plupart des commandes indisponibles n'ont aucune ligne d'article, voir le journal de qualité) |
| Commandes | Nombre de commandes distinctes |
| Panier moyen | Chiffre d'affaires / nombre de commandes |
| Taux de retard | Part des commandes livrées après la date promise |
| Délai de livraison | Jours entre l'achat et la livraison réelle (médiane) |
| Note moyenne et part d'avis négatifs | Moyenne des notes ; part des notes de 1 ou 2 |
| Taux de réachat | Part des clients uniques ayant passé au moins deux commandes |

Chaque indicateur est comparé à une référence : la même période de l'année précédente, la moyenne nationale, ou la prévision.

## 5. Le tableau de bord

Même identité visuelle que le projet accidents : bandeau de titre, titres qui posent un constat, couleurs qui ont un sens (orange quand c'est moins bien, vert quand c'est mieux).

1. **Vue d'ensemble** : chiffre d'affaires, commandes, panier moyen, note moyenne ; évolution mensuelle ; comparaison à l'année précédente.
2. **Où perd-on du chiffre d'affaires** : annulations et indisponibilités par catégorie, par État et par vendeur ; les vendeurs qui concentrent les pertes.
3. **Livraison et satisfaction** : taux de retard et délais par État ; note moyenne selon le retard.
4. **Clients** : taux de réachat ; segmentation selon la récence, la fréquence et le montant des achats ; effet de la première expérience (retard, mauvaise note) sur le retour du client.
5. **Prévision et suivi en direct** : courbe du réel comparé au prévu, avec la marge d'incertitude ; écart du jour.
6. **Qualité et méthode** : contrôles, définitions, limites.

## 6. La prévision des ventes

**Ce qu'on prévoit.** Le chiffre d'affaires et le nombre de commandes **par jour**, sur les 14 jours suivants. Le mois est écarté : une vingtaine de points ne suffit pas, et la saisonnalité annuelle ne peut pas s'apprendre sur moins de deux années complètes.

**Les modèles, du plus simple au plus avancé.**

1. **Références** : « comme hier », « comme le même jour la semaine dernière ». Un modèle qui ne les bat pas ne sert à rien.
2. **Séries temporelles classiques** : lissage exponentiel (Holt-Winters), SARIMA.
3. **Gradient boosting avec facteurs** (LightGBM) : jour de la semaine, jours fériés brésiliens, Black Friday, ventes des jours précédents, moyennes glissantes.

**Évaluation.** Validation sur des périodes que le modèle n'a pas vues, en avançant dans le temps comme en conditions réelles. Erreurs comparées avec la MAE et le WAPE (erreur en pourcentage, pondérée par les volumes). Le meilleur modèle est retenu ; les scores de tous les modèles sont gardés dans un rapport versionné.

**Marge d'incertitude.** Un intervalle à 80 %, calculé à partir des erreurs observées sur les périodes de validation.

**Pas de deep learning.** Un réseau de neurones demande des milliers d'observations ; avec environ 600 jours, il apprendrait le bruit. Ce choix est assumé et expliqué dans le README.

**Table de résultats `previsions`.**

| Colonne | Contenu |
|---|---|
| `date_cible` | Jour prévu |
| `indicateur` | Chiffre d'affaires ou commandes |
| `valeur_prevue` | Prévision |
| `borne_basse`, `borne_haute` | Intervalle à 80 % |
| `modele` | Nom et version du modèle |
| `date_calcul` | Moment où la prévision a été faite |

## 7. Le suivi « en direct » (simulé)

Les données s'arrêtent en 2018 : aucune nouvelle commande n'arrive. Le temps réel est donc **simulé**, et le README le dit clairement.

- Un script Python **rejoue l'historique** : à intervalle régulier (par exemple toutes les 30 secondes), il insère dans PostgreSQL les commandes du jour simulé suivant.
- Le module de prévision met à jour sa prévision avec ce nouveau jour.
- La page « Suivi en direct » de Power BI est connectée **en direct** à PostgreSQL (mode DirectQuery) et se rafraîchit automatiquement : on voit le réel avancer face à la prévision.

**Limite.** L'actualisation automatique fonctionne dans Power BI Desktop. Une fois le rapport publié en ligne, elle dépend de la licence et d'une passerelle vers la base ; ce n'est pas l'objet du projet.

## 8. Architecture

```
CSV Olist ──> ingestion Python + contrôles ──> PostgreSQL (schéma brut)
                                                   │
                                          dbt : nettoyage, tests, tables d'analyse
                                                   │
             simulation (rejeu jour par jour) ──>  PostgreSQL  <── module de prévision (table previsions)
                                                   │
                                Power BI : pages d'analyse (import) + suivi en direct (DirectQuery)
```

**Outils.** Python (pandas, statsmodels, LightGBM), PostgreSQL, dbt avec l'adaptateur PostgreSQL, Power BI Desktop au format projet (`.pbip`), Git et GitHub.

**Arborescence du dépôt.**

```
ventes-olist/
├── ingestion/        chargement des CSV et contrôles
├── transformation/   projet dbt
├── prevision/        modèles, évaluation, écriture des prévisions
├── simulation/       rejeu de l'historique
├── powerbi/          projet Power BI (.pbip) et thème
└── docs/             cadrage, journal de qualité, captures
```

## 9. Hors périmètre

- Marge et rentabilité : pas de données de coût.
- Analyse du texte des avis (en portugais) : possible plus tard, pas dans cette version.
- Recommandation de produits.
- Déploiement en ligne et automatisation planifiée.

## 10. Étapes

1. Téléchargement des données depuis Kaggle, installation de PostgreSQL, création du dépôt.
2. Ingestion, contrôles et premier journal de qualité.
3. Modèle dbt et tests.
4. Analyse exploratoire : premiers constats pour orienter les pages.
5. Tableau de bord, pages 1 à 4 et 6.
6. Module de prévision et évaluation.
7. Simulation, page de suivi en direct.
8. README, captures, démonstration PDF.

## 11. Points à trancher

- **Monnaie** : afficher en réals brésiliens (R$), monnaie d'origine, ou convertir en euros avec un taux fixe et documenté ?
- **Langue des catégories** : traduction française complète, ou anglais fourni par Olist ?
- **Rythme de la simulation** : un jour simulé toutes les 30 secondes, ou plus lent pour une démonstration ?
