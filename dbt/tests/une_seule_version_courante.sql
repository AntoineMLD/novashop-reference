-- Un client / produit ne doit avoir qu'UNE version courante. Le test échoue s'il renvoie des lignes.
select 'client' as dimension, client_id as id, count(*) as nb
from {{ ref('dim_client') }} where est_courant group by client_id having count(*) > 1
union all
select 'produit', produit_id, count(*)
from {{ ref('dim_produit') }} where est_courant group by produit_id having count(*) > 1
