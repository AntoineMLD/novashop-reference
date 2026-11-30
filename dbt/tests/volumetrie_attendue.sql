-- Volumes attendus par le brief (§6) après chaque lot. Renvoie les tables en écart.
-- Le lot est passé par la chaîne : dbt test --vars '{"lot": "lot2"}'
{% set attendus = {
    'lot1': {'dim_client': 500, 'dim_produit': 80, 'dim_categorie': 8, 'fct_ventes': 0},
    'lot2': {'dim_client': 595, 'dim_produit': 95, 'dim_categorie': 9, 'fct_ventes': 5000},
} %}
{% set lot = var('lot') %}

{% if lot in attendus %}
with mesures as (
    select 'dim_client' as table_olap, count(*) as obtenu from {{ ref('dim_client') }}
    union all select 'dim_produit',   count(*) from {{ ref('dim_produit') }}
    union all select 'dim_categorie', count(*) from {{ ref('dim_categorie') }}
    union all select 'fct_ventes',    count(*) from {{ ref('fct_ventes') }}
),
attendus as (
    {% for table, n in attendus[lot].items() %}
    select '{{ table }}' as table_olap, {{ n }} as attendu {% if not loop.last %}union all{% endif %}
    {% endfor %}
)
select m.table_olap, a.attendu, m.obtenu
from mesures m join attendus a using (table_olap)
where m.obtenu <> a.attendu
{% else %}
-- Lot sans volumétrie connue : rien à vérifier
select 1 where false
{% endif %}
