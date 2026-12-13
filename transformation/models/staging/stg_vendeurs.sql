select
    seller_id                  as id_vendeur,
    seller_zip_code_prefix     as code_postal,
    initcap(seller_city)       as ville,
    upper(seller_state)        as code_etat
from {{ source('brut', 'vendeurs') }}
