-- Montants par commande : articles d'un côté, paiements de l'autre.
with articles as (
    select id_commande, count(*) as nombre_articles, sum(prix) as montant_articles, sum(frais_port) as frais_port
    from {{ ref('stg_lignes_commande') }}
    group by 1
),

paiements as (
    select id_commande, sum(montant) as montant_paye, count(*) as nombre_paiements
    from {{ ref('stg_paiements') }}
    group by 1
)

select
    c.id_commande,
    coalesce(a.nombre_articles, 0)   as nombre_articles,
    coalesce(a.montant_articles, 0)  as montant_articles,
    coalesce(a.frais_port, 0)        as frais_port,
    coalesce(p.montant_paye, 0)      as montant_paye,
    coalesce(p.nombre_paiements, 0)  as nombre_paiements,
    a.id_commande is not null        as a_des_articles,
    -- écart de plus d'un réal entre ce qui est payé et prix + frais de port (journal de qualité)
    (a.id_commande is not null and p.id_commande is not null
        and abs(a.montant_articles + a.frais_port - p.montant_paye) > 1) as ecart_paiement
from {{ ref('stg_commandes') }} as c
left join articles as a on a.id_commande = c.id_commande
left join paiements as p on p.id_commande = c.id_commande
