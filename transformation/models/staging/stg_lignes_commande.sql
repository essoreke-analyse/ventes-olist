-- Une ligne par article commandé.
select
    order_id                         as id_commande,
    order_item_id::int               as numero_ligne,
    product_id                       as id_produit,
    seller_id                        as id_vendeur,
    shipping_limit_date::timestamp   as date_limite_expedition,
    price::numeric(12, 2)            as prix,
    freight_value::numeric(12, 2)    as frais_port
from {{ source('brut', 'lignes_commande') }}
