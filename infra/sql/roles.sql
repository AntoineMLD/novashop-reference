-- =====================================================================
-- NovaShop - Rôles, utilisateurs et droits (§8)      Contrat C4 - P3
-- Joué sur LES DEUX serveurs (les rôles existent au niveau du serveur)
-- par infra/initdb/01_init.sh, avec les variables psql :
--   base (oltp|olap), etl_pw, melody_pw, antoine_pw, elie_pw, analyst_pw
-- Aucun mot de passe n'est écrit ici : ils viennent du fichier .env.
-- =====================================================================
\set ON_ERROR_STOP on

-- 1. Rôles groupes (pas de connexion directe)
--    engineer : tous les droits, SANS être superutilisateur.
--    CREATEDB sert uniquement au test de restauration des sauvegardes.
CREATE ROLE engineer NOLOGIN NOSUPERUSER CREATEDB NOCREATEROLE;
CREATE ROLE analyst  NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;

-- 2. Utilisateurs nominatifs + utilisateur technique
CREATE ROLE etl_runner   LOGIN PASSWORD :'etl_pw'     IN ROLE engineer;
CREATE ROLE melody       LOGIN PASSWORD :'melody_pw'  IN ROLE engineer;
CREATE ROLE antoine      LOGIN PASSWORD :'antoine_pw' IN ROLE engineer;
CREATE ROLE elie         LOGIN PASSWORD :'elie_pw'    IN ROLE engineer;
CREATE ROLE analyst_demo LOGIN PASSWORD :'analyst_pw' IN ROLE analyst;

-- 3. Tout objet créé par un engineer appartient au rôle engineer
--    (sinon une table créée par Melody ne peut pas être supprimée par Antoine)
ALTER ROLE etl_runner SET role = 'engineer';
ALTER ROLE melody     SET role = 'engineer';
ALTER ROLE antoine    SET role = 'engineer';
ALTER ROLE elie       SET role = 'engineer';

-- 4. Personne ne se connecte sans droit explicite
REVOKE ALL ON DATABASE postgres FROM PUBLIC;
REVOKE ALL ON DATABASE :"base"  FROM PUBLIC;
ALTER DATABASE :"base" OWNER TO engineer;      -- engineer possède la base et son schéma public

SELECT :'base' = 'olap' AS est_olap \gset

\if :est_olap
    -- ===== Serveur OLAP =====
    GRANT CONNECT ON DATABASE olap TO analyst;

    SET ROLE engineer;
    CREATE SCHEMA IF NOT EXISTS raw;        -- copie brute de l'OLTP (ETL 2)
    CREATE SCHEMA IF NOT EXISTS snapshots;  -- historique dbt (sauvegarde partielle)
    CREATE SCHEMA IF NOT EXISTS marts;      -- dimensions et faits (lus par analyst)
    CREATE SCHEMA IF NOT EXISTS ops;        -- journal + indicateurs SLA

    -- analyst : lecture seule sur marts et ops, rien sur raw ni snapshots (RGPD)
    GRANT USAGE ON SCHEMA marts, ops TO analyst;
    GRANT SELECT ON ALL TABLES IN SCHEMA marts, ops TO analyst;
    -- dbt supprime et recrée les tables à chaque run : les droits doivent suivre
    ALTER DEFAULT PRIVILEGES IN SCHEMA marts GRANT SELECT ON TABLES TO analyst;
    ALTER DEFAULT PRIVILEGES IN SCHEMA ops   GRANT SELECT ON TABLES TO analyst;
    RESET ROLE;
\else
    -- ===== Serveur OLTP : analyst n'a AUCUN droit (pas même CONNECT) =====
    SET ROLE engineer;
    \i /novashop/sql/oltp/schema.sql
    RESET ROLE;
\endif