# Journal de qualité des données

Chaque entrée dit ce qui a été trouvé, combien de lignes sont concernées, et ce qui a été décidé.
Les chiffres viennent de la couche brute (schéma `brut`), juste après l'ingestion du 13/12/2026.

## 1. Ingestion

Les 9 fichiers sont complets : colonnes attendues, encodage UTF-8, et même nombre de lignes dans le fichier et dans la base. Détail dans `docs/rapport_ingestion.md`.

## 2. Constats et décisions

### Période couverte

Les commandes vont du 4 septembre 2016 au 17 octobre 2018, mais les extrémités sont presque vides : 4 commandes en septembre 2016, aucune en novembre 2016, 1 en décembre 2016, puis 16 en septembre 2018 et 4 en octobre 2018.

**Fin d'extraction tronquée (découverte pendant la prévision).** Les commandes quotidiennes, stables autour de 250 par jour, chutent à partir du 22 août 2018 jusqu'à zéro le 30 août. Ce n'est pas une baisse réelle de l'activité : l'extraction s'arrête en cours de route. Avant cette correction, les dernières fenêtres de validation et la prévision apprenaient cette fausse chute (la prévision de septembre tombait à 3 000 R$ par jour au lieu d'environ 25 000).

**Décision.** Les analyses de tendance et la prévision utilisent du 1er janvier 2017 au 21 août 2018, dernier jour aux données complètes (variable `fin_analyse` de dbt). Les autres commandes restent dans la base et dans les totaux, avec un indicateur `dans_periode_analyse`.

### Commandes annulées ou indisponibles sans articles

1 234 commandes sont annulées (625) ou indisponibles (609). Or 603 des 609 commandes indisponibles et 164 des 625 annulées n'ont **aucune ligne d'article** : on ne connaît ni le produit, ni le vendeur, ni le prix. En revanche, toutes ont un paiement enregistré.

**Décision.** Le chiffre d'affaires perdu se calcule sur le **montant payé** (frais de port compris), pas sur le prix des articles. Les analyses par catégorie ou par vendeur des pertes ne portent que sur les commandes qui ont des articles, et le tableau de bord le précise.

### Statuts et dates de livraison incohérents

- 8 commandes ont le statut « livrée » mais pas de date de livraison.
- 6 commandes ont une date de livraison mais un autre statut que « livrée ».
- 166 commandes ont été remises au transporteur **avant** d'être achetées, et 23 ont été livrées au client avant d'être remises au transporteur.
- Aucune commande n'est livrée avant l'achat, et aucune n'est validée avant l'achat.

**Décision.** Ces commandes sont gardées dans le chiffre d'affaires, mais exclues des calculs de délai et de retard, avec un indicateur `dates_incoherentes`. Un test dbt surveille leur nombre.

### Commandes en cours

1 729 commandes ne sont ni livrées ni annulées (expédiées, facturées, en préparation, créées, approuvées), surtout en fin de période.

**Décision.** Elles comptent dans le chiffre d'affaires (la vente a eu lieu), mais pas dans le taux de retard, qui ne porte que sur les commandes livrées.

### Avis en double

- 789 identifiants d'avis sont rattachés à plusieurs commandes.
- 547 commandes ont plusieurs avis.
- 768 commandes n'ont aucun avis.

**Décision.** La clé d'un avis devient le couple (avis, commande). Pour la note d'une commande, on garde l'avis le plus récent.

### Clients sous plusieurs identifiants

`customer_id` change à chaque commande : 99 441 identifiants pour 96 096 clients réels (`customer_unique_id`). Seuls 2 997 clients, environ 3 %, ont passé au moins deux commandes.

**Décision.** Toute mesure de fidélité se calcule sur `customer_unique_id`. Le taux de réachat sera faible, et c'est un constat en soi : la page « Clients » cherche ce qui distingue ces 3 %.

### Paiements

- 249 commandes ont un écart de plus d'un réal entre le total payé et la somme prix + frais de port.
- 9 paiements sont à 0 R$, et 3 ont un moyen de paiement « not_defined ».
- 1 commande n'a aucun paiement.

**Décision.** Le chiffre d'affaires des ventes se calcule sur les articles (prix hors frais de port) ; les paiements servent au chiffre d'affaires perdu et à l'analyse des moyens de paiement. Les écarts sont signalés, pas corrigés.

### Produits et catégories

- 610 produits n'ont pas de catégorie, ni de longueur de nom ou de description.
- 2 produits n'ont pas de dimensions ; 4 ont un poids de 0 g.
- 2 catégories n'ont pas de traduction : `pc_gamer` et `portateis_cozinha_e_preparadores_de_alimentos`.

**Décision.** Catégorie « Non renseignée » pour les produits sans catégorie ; traduction française de toutes les catégories, y compris les deux manquantes. Les poids nuls sont signalés.

### Géolocalisation

- 261 831 lignes sont des copies exactes d'autres lignes, et un même code postal a souvent plusieurs coordonnées.
- 42 points tombent hors du Brésil.
- 278 clients ont un code postal absent de la table.

**Décision.** Une position moyenne par code postal, calculée sans les points hors du Brésil. Les clients sans correspondance gardent leur État, qui suffit pour les cartes par État.

## 3. Contrôles automatiques dans dbt

`dbt build` lance 38 tests à chaque exécution. Ils reprennent les points ci-dessus pour qu'une nouvelle version des données ne passe pas sans contrôle :

- clés uniques et non vides (commandes, clients, produits, avis par commande, jours) ;
- relations entre tables (articles et commandes, produits, vendeurs, États) ;
- valeurs autorisées des statuts et des notes, montants et délais positifs ;
- traduction française présente pour chaque catégorie ;
- nombre de commandes aux dates incohérentes : 203 à la première ingestion, alerte au-delà de 300 ;
- même chiffre d'affaires dans la table des commandes et dans celle des articles.

Résultat au 13/12/2026 : 59 étapes réussies (3 tables de référence, 18 modèles, 38 tests), aucun avertissement.
