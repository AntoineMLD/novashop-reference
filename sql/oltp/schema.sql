-- =====================================================================
-- NovaShop - Base de production (OLTP)            Contrat C1 - P1
-- Exécuté automatiquement à la création du conteneur novashop-oltp,
-- avec le rôle engineer (les tables appartiennent donc à engineer).
-- Les contraintes sont un filet de sécurité : l'ETL valide tout avant
-- d'insérer, aucune contrainte ne doit lever d'erreur en temps normal.
-- =====================================================================

CREATE TABLE IF NOT EXISTS categories (
    categorie_id     INTEGER       PRIMARY KEY,
    libelle          VARCHAR(100)  NOT NULL CHECK (btrim(libelle) <> ''),
    updated_at       TIMESTAMP     NOT NULL,   -- valeur source conservée telle quelle
    date_traitement  TIMESTAMPTZ   NOT NULL    -- date réelle du chargement (lot)
);

CREATE TABLE IF NOT EXISTS produits (
    produit_id       INTEGER       PRIMARY KEY,
    libelle          VARCHAR(150)  NOT NULL,
    categorie_id     INTEGER       NOT NULL REFERENCES categories (categorie_id),
    prix             NUMERIC(10,2) NOT NULL CHECK (prix > 0),
    updated_at       TIMESTAMP     NOT NULL,
    date_traitement  TIMESTAMPTZ   NOT NULL
);

CREATE TABLE IF NOT EXISTS clients (
    client_id        INTEGER       PRIMARY KEY,
    nom              VARCHAR(100)  NOT NULL,   -- MAJUSCULES
    prenom           VARCHAR(100)  NOT NULL,   -- Initiale majuscule
    email            VARCHAR(255)  NOT NULL CHECK (email = lower(email)),
    telephone        VARCHAR(20),              -- NULL si vide dans la source
    adresse          VARCHAR(255)  NOT NULL,
    ville            VARCHAR(100)  NOT NULL,
    code_postal      CHAR(5)       NOT NULL CHECK (code_postal ~ '^[0-9]{5}$'),
    date_naissance   DATE          NOT NULL,
    updated_at       TIMESTAMP     NOT NULL,
    date_traitement  TIMESTAMPTZ   NOT NULL
);

CREATE TABLE IF NOT EXISTS ventes (
    vente_id         INTEGER       PRIMARY KEY,
    date_vente       DATE          NOT NULL,
    client_id        INTEGER       NOT NULL REFERENCES clients (client_id),
    produit_id       INTEGER       NOT NULL REFERENCES produits (produit_id),
    quantite         INTEGER       NOT NULL CHECK (quantite > 0),
    montant          NUMERIC(12,2) NOT NULL,
    date_traitement  TIMESTAMPTZ   NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_produits_categorie ON produits (categorie_id);
CREATE INDEX IF NOT EXISTS idx_ventes_client      ON ventes (client_id);
CREATE INDEX IF NOT EXISTS idx_ventes_produit     ON ventes (produit_id);
CREATE INDEX IF NOT EXISTS idx_ventes_date        ON ventes (date_vente);

-- RGPD : clients ayant exercé leur droit à l'effacement (ops/rgpd/effacer_client.py).
-- L'ETL ignore ces client_id : un lot suivant ne peut pas réimporter leurs données.
CREATE TABLE IF NOT EXISTS rgpd_effacements (
    client_id     INTEGER     PRIMARY KEY,
    date_demande  TIMESTAMPTZ NOT NULL DEFAULT now()
);