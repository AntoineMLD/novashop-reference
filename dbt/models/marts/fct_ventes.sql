-- Une ligne = une vente. Chargement INCRÉMENTAL : seules les nouvelles ventes sont ajoutées.
-- Chaque vente est reliée à la version COURANTE du client et du produit (§6).
{{ config(
    materialized = 'incremental',
    unique_key = 'vente_id',
    on_schema_change = 'fail'
) }}

select
    v.vente_id,
    to_char(v.date_vente, 'YYYYMMDD')::int   as date_id,
    c.client_sk,
    p.produit_sk,
    v.quantite,
    v.montant
from {{ source('raw', 'ventes') }} v
join {{ ref('dim_client') }}  c on c.client_id  = v.client_id  and c.est_courant
join {{ ref('dim_produit') }} p on p.produit_id = v.produit_id and p.est_courant
{% if is_incremental() %}
where not exists (select 1 from {{ this }} f where f.vente_id = v.vente_id)
{% endif %}
