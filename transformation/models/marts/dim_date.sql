-- Calendrier de septembre 2016 à octobre 2018, avec les jours fériés et événements commerciaux.
with jours as (
    select generate_series('2016-09-01'::date, '2018-10-31'::date, interval '1 day')::date as jour
),

evenements as (
    select date_evenement::date as jour, string_agg(evenement, ', ') as evenement, bool_or(type = 'Férié') as ferie,
           bool_or(type = 'Commercial') as evenement_commercial
    from {{ ref('evenements') }}
    group by 1
)

select
    j.jour,
    extract(year from j.jour)::int                                   as annee,
    extract(month from j.jour)::int                                  as mois,
    (array['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'])
        [extract(month from j.jour)::int] || ' ' || extract(year from j.jour)::int   as libelle_mois,
    date_trunc('month', j.jour)::date                                as debut_mois,
    date_trunc('week', j.jour)::date                                 as debut_semaine,
    extract(isodow from j.jour)::int                                 as numero_jour_semaine,
    (array['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'])
        [extract(isodow from j.jour)::int]                           as jour_semaine,
    extract(isodow from j.jour) >= 6                                 as week_end,
    coalesce(e.ferie, false)                                         as ferie,
    coalesce(e.evenement_commercial, false)                          as evenement_commercial,
    e.evenement,
    j.jour between '{{ var("debut_analyse") }}' and '{{ var("fin_analyse") }}' as dans_periode_analyse
from jours as j
left join evenements as e on e.jour = j.jour
