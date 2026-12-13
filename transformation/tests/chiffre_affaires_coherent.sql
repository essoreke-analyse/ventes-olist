-- Le chiffre d'affaires des tables commandes et articles doit être identique.
select abs(c.total - l.total) as ecart
from (select sum(chiffre_affaires) as total from {{ ref('fct_commandes') }}) as c,
     (select sum(prix) as total from {{ ref('fct_lignes_commande') }} where statut_groupe <> 'Perdue') as l
where abs(c.total - l.total) > 0.01
