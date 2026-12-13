# Rapport d'ingestion

*Généré automatiquement par `ingestion/charger_postgres.py` le 13/12/2026 à 13:10.*

| Table | Fichier | Lignes CSV | Lignes en base | Doublons de clé | Lignes identiques | Empreinte |
|---|---|---:|---:|---:|---:|---|
| `commandes` | `olist_orders_dataset.csv` | 99 441 | 99 441 | 0 | 0 | `8df58ef3d2d7e994` |
| `lignes_commande` | `olist_order_items_dataset.csv` | 112 650 | 112 650 | 0 | 0 | `0bc4d068c4fe38cb` |
| `paiements` | `olist_order_payments_dataset.csv` | 103 886 | 103 886 | 0 | 0 | `4f713964f2815dbb` |
| `avis` | `olist_order_reviews_dataset.csv` | 99 224 | 99 224 | 814 | 0 | `012b61c7593e34f5` |
| `clients` | `olist_customers_dataset.csv` | 99 441 | 99 441 | 0 | 0 | `983a422239e1712d` |
| `produits` | `olist_products_dataset.csv` | 32 951 | 32 951 | 0 | 0 | `3e6569628a17fbc7` |
| `vendeurs` | `olist_sellers_dataset.csv` | 3 095 | 3 095 | 0 | 0 | `1f643d2b950373b8` |
| `geolocalisation` | `olist_geolocation_dataset.csv` | 1 000 163 | 1 000 163 | 0 | 261 831 | `b514f6fc991b9566` |
| `traduction_categories` | `product_category_name_translation.csv` | 71 | 71 | 0 | 0 | `a81f0d1f27b27e72` |

## Valeurs vides par colonne

Seules les colonnes qui en contiennent sont listées.

- **commandes** : `order_approved_at` : 160, `order_delivered_carrier_date` : 1 783, `order_delivered_customer_date` : 2 965
- **avis** : `review_comment_title` : 87 658, `review_comment_message` : 58 274
- **produits** : `product_category_name` : 610, `product_name_lenght` : 610, `product_description_lenght` : 610, `product_photos_qty` : 610, `product_weight_g` : 2, `product_length_cm` : 2, `product_height_cm` : 2, `product_width_cm` : 2

Ces chiffres sont des constats, pas des corrections : le traitement est décidé dans dbt et justifié dans `docs/journal_qualite.md`.
