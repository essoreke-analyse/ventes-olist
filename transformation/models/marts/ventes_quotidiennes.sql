-- Ventes par jour, y compris les jours sans vente : la série utilisée par la prévision.
select
    d.jour,
    count(c.id_commande)                     as commandes,
    coalesce(sum(c.chiffre_affaires), 0)     as chiffre_affaires,
    d.jour_semaine,
    d.ferie,
    d.evenement_commercial,
    d.dans_periode_analyse
from {{ ref('dim_date') }} as d
left join {{ ref('fct_commandes') }} as c
    on c.jour_achat = d.jour and c.statut_groupe <> 'Perdue'
group by d.jour, d.jour_semaine, d.ferie, d.evenement_commercial, d.dans_periode_analyse
