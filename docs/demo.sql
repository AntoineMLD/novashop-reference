-- =====================================================================
-- NovaShop - requêtes de démonstration (soutenance)
-- docker compose exec olap bash -c 'PGPASSWORD=$ANTOINE_PASSWORD psql -U antoine -h localhost -d olap -f /novashop/docs/demo.sql'
-- =====================================================================

\echo '1. Un client qui a déménagé : deux versions, l''ancienne adresse reste consultable'
SELECT client_id, nom, adresse, ville, code_postal,
       date_debut::date AS debut, date_fin::date AS fin, est_courant
FROM marts.dim_client
WHERE client_id = (SELECT client_id FROM marts.dim_client
                   GROUP BY client_id HAVING count(DISTINCT ville) > 1 ORDER BY client_id LIMIT 1)
ORDER BY date_debut;

\echo '2. Un produit recatégorisé : l''ancienne catégorie reste consultable'
SELECT p.produit_id, p.libelle, p.categorie_id, c.libelle AS categorie, p.prix, p.est_courant
FROM marts.dim_produit p JOIN marts.dim_categorie c USING (categorie_id)
WHERE p.produit_id = (SELECT produit_id FROM marts.dim_produit
                      GROUP BY produit_id HAVING count(*) > 1 ORDER BY produit_id LIMIT 1)
ORDER BY p.date_debut;

\echo '3. Catégorie renommée (type 1) : seul le nouveau libellé existe'
SELECT * FROM marts.dim_categorie ORDER BY categorie_id;

\echo '4. Combien de versions ? (volumes du brief)'
SELECT 'dim_client' AS table_olap, count(*) AS lignes, count(*) FILTER (WHERE est_courant) AS courantes FROM marts.dim_client
UNION ALL SELECT 'dim_produit', count(*), count(*) FILTER (WHERE est_courant) FROM marts.dim_produit
UNION ALL SELECT 'dim_categorie', count(*), NULL FROM marts.dim_categorie
UNION ALL SELECT 'fct_ventes', count(*), NULL FROM marts.fct_ventes;

\echo '5. Chiffre d''affaires par catégorie et par trimestre (jointure en flocon)'
SELECT d.annee, d.trimestre, c.libelle AS categorie, sum(f.montant) AS ca, sum(f.quantite) AS articles
FROM marts.fct_ventes f
JOIN marts.dim_date d      ON d.date_id = f.date_id
JOIN marts.dim_produit p   ON p.produit_sk = f.produit_sk
JOIN marts.dim_categorie c ON c.categorie_id = p.categorie_id
GROUP BY d.annee, d.trimestre, c.libelle
ORDER BY d.annee, d.trimestre, ca DESC
LIMIT 12;

\echo '6. Top 5 des villes par chiffre d''affaires'
SELECT cl.ville, count(*) AS ventes, sum(f.montant) AS ca
FROM marts.fct_ventes f JOIN marts.dim_client cl ON cl.client_sk = f.client_sk
GROUP BY cl.ville ORDER BY ca DESC LIMIT 5;

\echo '7. Indicateurs SLA'
SELECT indicateur, valeur, unite, cible, respecte FROM ops.v_sla;
