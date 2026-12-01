# Architecture

## Vue d'ensemble

```
sources/lotN/*.csv
      │  ETL 1 (etl/charger.py, pandas)          nettoyage, rejets -> rejets/, upsert
      ▼
┌──────────────┐
│ OLTP  :5433  │  base oltp : categories, produits, clients, ventes (+ rgpd_effacements)
└──────────────┘
      │  ETL 2 étape 1 (etl2/copier.py)          copie complète TRUNCATE + COPY
      ▼
┌──────────────────────────────────────────────────────────────┐
│ OLAP  :5434   base olap                                       │
│   raw        copie brute de l'OLTP                            │
│   snapshots  snap_clients, snap_produits   (dbt snapshot)     │
│   marts      dim_* + fct_ventes            (dbt run)          │
│   ops        etl_log + vues SLA            (ops/sla)          │
└──────────────────────────────────────────────────────────────┘

Airflow (novashop_chaine, tous les jours à 6 h) orchestre tout ; chaque étape écrit
une ligne dans logs/etl_log.csv ; un échec envoie une alerte Slack (DAG + tâche).
Conteneur backup : pg_dump complet (2 h) et partiel (snapshots, toutes les heures) par cron.
Grafana lit ops.v_sla avec l'utilisateur analyst_demo (lecture seule).
```

## Pourquoi deux bases et pas deux schémas

Le brief impose deux bases. Le droit de connexion (`CONNECT`) se donne base par base :
c'est ce qui permet que l'analyst « ne puisse pas se connecter à l'OLTP ». Conséquence :
une requête ne peut pas lire les deux bases, d'où l'étape de copie OLTP -> `raw`.

## OLTP

| Table | Clé | Points notables |
|-------|-----|-----------------|
| categories | categorie_id | libellé non vide |
| produits | produit_id | FK categories, prix NUMERIC(10,2) > 0 |
| clients | client_id | code_postal CHAR(5) (le 0 de 06000 est conservé), e-mail en minuscules, téléphone NULL possible |
| ventes | vente_id | FK clients / produits, quantité > 0 |

Chaque table a `updated_at` (source, conservée telle quelle) et `date_traitement`
(horodatage du chargement, identique à celui de la ligne du journal).
Upsert « seulement si une valeur a changé » : une relance ne modifie rien.

## OLAP - schéma en flocon

```
                 dim_date (date_id)
                      │
dim_client ──── fct_ventes ──── dim_produit ──── dim_categorie
(client_sk)   (une ligne = une vente)  (produit_sk)      (categorie_id)
```

| Table | Type | Source | Remarque |
|-------|------|--------|----------|
| dim_client | SCD type 2 | snap_clients | une ligne par version ; client_sk = dbt_scd_id (clé stable) |
| dim_produit | SCD type 2 | snap_produits | ancien prix / ancienne catégorie conservés |
| dim_categorie | type 1 | raw.categories | un libellé corrigé écrase l'ancien |
| dim_date | fixe | raw.ventes | un jour par ligne entre la 1re et la dernière vente |
| fct_ventes | incrémental | raw.ventes | reliée à la version courante du client et du produit |

### Historisation (dbt snapshot, stratégie check)

dbt compare les colonnes métier listées (`check_cols`) à la version courante ; une nouvelle
version n'est créée que si une valeur a changé. `date_traitement` et `updated_at` sont
exclus, sinon chaque relance créerait de fausses versions.

### Volumes obtenus

| Table | Après lot 1 | Après lot 2 | Explication |
|-------|-------------|-------------|-------------|
| dim_client | 500 | 595 | 550 clients + 40 déménagements + 5 noms corrigés |
| dim_produit | 80 | 95 | 85 produits + 10 recatégorisés |
| dim_categorie | 8 | 9 | « Sport » renommé (écrasé) + « Jardin » |
| fct_ventes | 0 | 5 000 | |
| dim_date | 0 | 655 | du 15/01/2024 au 30/10/2025 |

Ces volumes sont vérifiés automatiquement par le test dbt `volumetrie_attendue`.

## Qualité des données (ETL 1)

Règles dans `etl/nettoyage.py`, testées par `tests/test_nettoyage.py`.
Une ligne invalide n'arrête jamais le chargement : elle est écrite dans
`rejets/<table>_<horodatage>.csv` avec son motif et comptée dans `lignes_rejetees`.
Un fichier illisible (en-tête inattendu) est une erreur : la tâche échoue et Slack est alerté.
