select
    p.product_id                                         as id_produit,
    coalesce(p.product_category_name, 'non_renseignee')  as categorie_pt,
    coalesce(c.categorie_fr, 'Non renseignée')           as categorie,
    coalesce(c.famille, 'Non renseignée')                as famille,
    p.product_photos_qty::int                            as nombre_photos,
    nullif(p.product_weight_g::numeric, 0)               as poids_g,
    p.product_length_cm::numeric                         as longueur_cm,
    p.product_height_cm::numeric                         as hauteur_cm,
    p.product_width_cm::numeric                          as largeur_cm
from {{ source('brut', 'produits') }} as p
left join {{ ref('categories') }} as c
    on c.categorie_pt = p.product_category_name
