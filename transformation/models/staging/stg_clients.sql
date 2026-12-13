-- customer_id change à chaque commande ; customer_unique_id identifie la personne.
select
    customer_id                           as id_client_commande,
    customer_unique_id                    as id_client,
    customer_zip_code_prefix              as code_postal,
    initcap(customer_city)                as ville,
    upper(customer_state)                 as code_etat
from {{ source('brut', 'clients') }}
