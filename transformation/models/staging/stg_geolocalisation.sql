-- Une position moyenne par code postal, sans les points hors du Brésil.
select
    geolocation_zip_code_prefix              as code_postal,
    avg(geolocation_lat::numeric)            as latitude,
    avg(geolocation_lng::numeric)            as longitude,
    count(*)                                 as nombre_points
from {{ source('brut', 'geolocalisation') }}
where geolocation_lat::numeric between -33.8 and 5.3
  and geolocation_lng::numeric between -74.0 and -34.7
group by 1
