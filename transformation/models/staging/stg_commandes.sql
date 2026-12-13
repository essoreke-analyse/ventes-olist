-- Une ligne par commande : dates typées, statut regroupé, indicateurs de qualité.
with source as (
    select * from {{ source('brut', 'commandes') }}
),

typee as (
    select
        order_id                                          as id_commande,
        customer_id                                       as id_client_commande,
        order_status                                      as statut,
        order_purchase_timestamp::timestamp               as date_achat,
        order_approved_at::timestamp                      as date_validation,
        order_delivered_carrier_date::timestamp           as date_remise_transporteur,
        order_delivered_customer_date::timestamp          as date_livraison,
        order_estimated_delivery_date::timestamp::date    as date_livraison_promise
    from source
)

select
    *,
    case
        when statut = 'delivered' then 'Livrée'
        when statut in ('canceled', 'unavailable') then 'Perdue'
        else 'En cours'
    end as statut_groupe,
    -- incohérences relevées dans le journal de qualité : exclues des calculs de délai
    (
        (statut = 'delivered' and date_livraison is null)
        or (statut <> 'delivered' and date_livraison is not null)
        or date_remise_transporteur < date_achat
        or date_livraison < date_remise_transporteur
        or date_livraison < date_achat
    ) is true as dates_incoherentes,
    date_achat::date between '{{ var("debut_analyse") }}' and '{{ var("fin_analyse") }}' as dans_periode_analyse
from typee
