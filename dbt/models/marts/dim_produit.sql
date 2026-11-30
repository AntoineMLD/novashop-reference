-- Une ligne par VERSION de produit (SCD type 2) : ancien prix / ancienne catégorie conservés.
select
    dbt_scd_id                       as produit_sk,
    produit_id,
    libelle,
    categorie_id,
    prix,
    dbt_valid_from                   as date_debut,
    dbt_valid_to                     as date_fin,
    dbt_valid_to is null             as est_courant
from {{ ref('snap_produits') }}
