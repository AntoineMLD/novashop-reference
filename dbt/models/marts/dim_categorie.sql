-- Type 1 : simple copie, un libellé corrigé écrase l'ancien.
select
    categorie_id,
    libelle
from {{ source('raw', 'categories') }}
