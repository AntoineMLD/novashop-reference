-- Une ligne par VERSION de client (SCD type 2), construite depuis le snapshot.
-- RGPD : email, téléphone et date de naissance restent dans snapshots (non lisible
-- par analyst) ; on n'expose qu'une tranche d'âge.
select
    dbt_scd_id                       as client_sk,     -- clé stable : ne change pas d'un run à l'autre
    client_id,
    nom,
    prenom,
    adresse,
    ville,
    code_postal,
    case
        when date_part('year', age(current_date, date_naissance)) < 25 then '18-24'
        when date_part('year', age(current_date, date_naissance)) < 35 then '25-34'
        when date_part('year', age(current_date, date_naissance)) < 45 then '35-44'
        when date_part('year', age(current_date, date_naissance)) < 55 then '45-54'
        when date_part('year', age(current_date, date_naissance)) < 65 then '55-64'
        else '65+'
    end                              as tranche_age,
    dbt_valid_from                   as date_debut,
    dbt_valid_to                     as date_fin,      -- NULL = version courante
    dbt_valid_to is null             as est_courant
from {{ ref('snap_clients') }}
