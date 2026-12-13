-- Un avis peut être rattaché à plusieurs commandes : la clé est le couple (avis, commande).
select distinct on (review_id, order_id)
    review_id                                  as id_avis,
    order_id                                   as id_commande,
    review_score::int                          as note,
    nullif(trim(review_comment_title), '')     as titre_commentaire,
    nullif(trim(review_comment_message), '')   as commentaire,
    review_creation_date::timestamp            as date_avis,
    review_answer_timestamp::timestamp         as date_reponse
from {{ source('brut', 'avis') }}
order by review_id, order_id, review_answer_timestamp desc
