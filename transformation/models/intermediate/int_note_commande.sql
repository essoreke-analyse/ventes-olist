-- Une note par commande : l'avis le plus récent quand il y en a plusieurs.
select distinct on (id_commande)
    id_commande,
    note,
    commentaire is not null as a_commentaire,
    date_avis
from {{ ref('stg_avis') }}
order by id_commande, date_reponse desc nulls last, date_avis desc
