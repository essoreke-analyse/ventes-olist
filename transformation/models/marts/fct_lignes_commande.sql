-- Une ligne par article : pour les analyses par catégorie et par vendeur.
select
    l.id_commande,
    l.numero_ligne,
    l.id_produit,
    l.id_vendeur,
    c.id_client,
    c.jour_achat,
    c.statut_groupe,
    c.en_retard,
    c.note,
    p.categorie,
    p.famille,
    l.prix,
    l.frais_port,
    c.dans_periode_analyse
from {{ ref('stg_lignes_commande') }} as l
join {{ ref('fct_commandes') }} as c on c.id_commande = l.id_commande
left join {{ ref('stg_produits') }} as p on p.id_produit = l.id_produit
