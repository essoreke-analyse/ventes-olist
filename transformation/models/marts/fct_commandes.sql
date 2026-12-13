-- Une ligne par commande : la table centrale du tableau de bord.
with commandes as (
    select
        c.*,
        cl.id_client,
        cl.code_etat,
        m.nombre_articles, m.montant_articles, m.frais_port, m.montant_paye, m.a_des_articles, m.ecart_paiement,
        n.note,
        n.a_commentaire
    from {{ ref('stg_commandes') }} as c
    left join {{ ref('stg_clients') }} as cl on cl.id_client_commande = c.id_client_commande
    left join {{ ref('int_montants_commande') }} as m on m.id_commande = c.id_commande
    left join {{ ref('int_note_commande') }} as n on n.id_commande = c.id_commande
),

calcul as (
    select
        *,
        -- les délais ne se calculent que sur des commandes livrées aux dates cohérentes
        case when statut = 'delivered' and not dates_incoherentes
             then round(extract(epoch from date_livraison - date_achat) / 86400.0, 1) end   as delai_livraison_jours,
        case when statut = 'delivered' and not dates_incoherentes
             then date_livraison::date - date_livraison_promise end                          as retard_jours,
        row_number() over (partition by id_client order by date_achat, id_commande)          as rang_commande_client,
        count(*) over (partition by id_client)                                                as nombre_commandes_client
    from commandes
)

select
    id_commande,
    id_client,
    code_etat,
    date_achat,
    date_achat::date                                                  as jour_achat,
    date_livraison,
    date_livraison_promise,
    statut,
    statut_groupe,
    nombre_articles,
    case when statut_groupe <> 'Perdue' then montant_articles else 0 end   as chiffre_affaires,
    case when statut_groupe <> 'Perdue' then frais_port else 0 end         as frais_port,
    montant_paye,
    case when statut_groupe = 'Perdue' then montant_paye else 0 end        as chiffre_affaires_perdu,
    delai_livraison_jours,
    retard_jours,
    case when retard_jours is null then null else retard_jours > 0 end     as en_retard,
    note,
    case when note is null then null else note <= 2 end                    as avis_negatif,
    a_commentaire,
    rang_commande_client,
    rang_commande_client = 1                                               as premiere_commande,
    nombre_commandes_client > 1                                            as client_recurrent,
    a_des_articles,
    ecart_paiement,
    dates_incoherentes,
    dans_periode_analyse
from calcul
