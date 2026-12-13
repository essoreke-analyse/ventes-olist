-- 203 commandes aux dates incohérentes à la première ingestion (journal de qualité).
-- Au-delà de 300, une nouvelle version des données a un problème : on alerte.
{{ config(severity='warn') }}
select count(*) as nombre
from {{ ref('stg_commandes') }}
where dates_incoherentes
having count(*) > 300
