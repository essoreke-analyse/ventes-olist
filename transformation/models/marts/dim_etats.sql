-- États brésiliens, avec la position moyenne des clients pour les cartes.
select
    e.code_etat,
    e.nom_etat,
    e.region,
    avg(g.latitude)  as latitude,
    avg(g.longitude) as longitude
from {{ ref('etats') }} as e
left join {{ ref('stg_clients') }} as c on c.code_etat = e.code_etat
left join {{ ref('stg_geolocalisation') }} as g on g.code_postal = c.code_postal
group by 1, 2, 3
