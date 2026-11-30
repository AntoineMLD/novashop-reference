-- Une ligne par jour entre la première et la dernière vente (0 ligne tant qu'il n'y a pas de vente).
with bornes as (
    select min(date_vente) as premier_jour, max(date_vente) as dernier_jour
    from {{ source('raw', 'ventes') }}
),
jours as (
    select generate_series(premier_jour, dernier_jour, interval '1 day')::date as jour
    from bornes
    where premier_jour is not null
)
select
    to_char(jour, 'YYYYMMDD')::int                      as date_id,
    jour                                                as date,
    extract(year from jour)::int                        as annee,
    extract(quarter from jour)::int                     as trimestre,
    extract(month from jour)::int                       as mois,
    (array['janvier','février','mars','avril','mai','juin','juillet',
           'août','septembre','octobre','novembre','décembre'])[extract(month from jour)::int]
                                                        as libelle_mois,
    extract(day from jour)::int                         as jour_du_mois,
    extract(isodow from jour)::int                      as jour_semaine,      -- 1 = lundi
    (array['lundi','mardi','mercredi','jeudi','vendredi','samedi','dimanche'])[extract(isodow from jour)::int]
                                                        as libelle_jour
from jours
