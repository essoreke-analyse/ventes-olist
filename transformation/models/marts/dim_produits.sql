select id_produit, categorie, famille, nombre_photos, poids_g
from {{ ref('stg_produits') }}
