select v.id_vendeur, v.ville, v.code_etat, e.nom_etat, e.region
from {{ ref('stg_vendeurs') }} as v
left join {{ ref('etats') }} as e on e.code_etat = v.code_etat
