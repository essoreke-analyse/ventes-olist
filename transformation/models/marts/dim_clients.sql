-- Une ligne par client réel (customer_unique_id), avec sa première expérience et son segment RFM.
with commandes as (
    select * from {{ ref('fct_commandes') }} where statut_groupe <> 'Perdue'
),

par_client as (
    select
        id_client,
        min(date_achat)                    as premiere_commande,
        max(date_achat)                    as derniere_commande,
        count(*)                           as nombre_commandes,
        sum(chiffre_affaires)              as chiffre_affaires
    from commandes
    group by 1
),

premiere as (
    -- première commande non perdue du client
    select distinct on (id_client)
        id_client, code_etat, en_retard as premiere_en_retard, note as premiere_note,
        delai_livraison_jours as premier_delai_jours
    from commandes
    order by id_client, date_achat, id_commande
),

reference as (
    select (max(jour_achat) + 1) as date_reference from commandes where dans_periode_analyse
),

rfm as (
    select
        p.*,
        (r.date_reference - p.derniere_commande::date) as recence_jours,
        ntile(5) over (order by r.date_reference - p.derniere_commande::date desc) as score_recence,
        ntile(5) over (order by p.chiffre_affaires)                                as score_montant
    from par_client as p
    cross join reference as r
)

select
    r.id_client,
    pr.code_etat,
    r.premiere_commande,
    r.derniere_commande,
    r.nombre_commandes,
    r.chiffre_affaires,
    r.recence_jours,
    r.score_recence,
    least(r.nombre_commandes, 3)                       as score_frequence,  -- 97 % des clients n'ont qu'une commande
    r.score_montant,
    r.nombre_commandes > 1                             as est_revenu,
    pr.premiere_en_retard,
    pr.premiere_note,
    pr.premier_delai_jours,
    case
        when r.nombre_commandes > 1 and r.score_recence >= 4 then 'Fidèles actifs'
        when r.nombre_commandes > 1                           then 'Fidèles à relancer'
        when r.score_montant = 5 and r.score_recence >= 4     then 'Nouveaux à fort potentiel'
        when r.score_recence >= 4                             then 'Nouveaux récents'
        when r.score_montant = 5                              then 'Gros acheteurs perdus'
        else 'Acheteurs ponctuels perdus'
    end                                                as segment
from rfm as r
left join premiere as pr on pr.id_client = r.id_client
