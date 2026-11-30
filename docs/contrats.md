# Contrats d'interface

Règle : modifier un contrat = une PR approuvée par la personne qui le consomme
(imposé par `.github/CODEOWNERS` + protection de `main`).
Principe : le code métier (`etl/`, `etl2/`) ne journalise pas, ne lit pas l'environnement
et ne connaît pas Airflow. Il reçoit des paramètres et renvoie un `ResultatEtape`.

| # | Contrat | Fichier | Écrit par | Consommé par |
|---|---------|---------|-----------|--------------|
| C1 | Schéma OLTP | `sql/oltp/schema.sql` | Melody | Antoine (copie raw, dbt) |
| C2 | Journal | `common/logging_etl.py`, `common/etape.py` | Elie | tous (via C3) |
| C3 | Points d'entrée | `etl/charger.py`, `etl2/copier.py`, commandes dbt | Melody, Antoine | Elie (DAG) |
| C4 | Environnement | `.env.example`, `common/config.py`, `infra/sql/roles.sql` | Elie | tous |
| C5 | Rejets | `rejets/` | Melody | Elie (SLA qualité) |
| C6 | Sortie OLAP | `dbt/` | Antoine | Elie (droits, sauvegarde, SLA), analysts |
| C7 | Recette chiffrée | `tests/`, `dbt/tests/` | tous | tous |

## C1 - Schéma OLTP
Tables `categories`, `produits`, `clients`, `ventes`, `rgpd_effacements`.
Chaque table de données a `updated_at` (source) et `date_traitement` (chargement).
Upsert uniquement si une valeur a changé ; ventes en `ON CONFLICT DO NOTHING` ;
un fichier = une transaction.

## C2 - Journal
`log_etape(pipeline, etape, fichier_entree, cible, heure_debut, heure_fin, lignes_traitees,
lignes_rejetees, statut, message)` ajoute une ligne à `logs/etl_log.csv` (colonnes du §7).
- `pipeline` = dag_id (`manuel` hors Airflow, `sauvegarde`, `rgpd`), `etape` = task_id ;
- `date_traitement` = `heure_debut` = valeur écrite dans les lignes OLTP ;
- `cible` = `<base>.<schéma>.<table>` ; statut `ok` | `skip` | `error` ;
- `executer_etape()` chronomètre, journalise **toujours** (même sur exception), relance l'erreur.

## C3 - Points d'entrée
```python
charger_categories(chemin, date_traitement) -> ResultatEtape   # etl/charger.py
charger_produits(chemin, date_traitement)   -> ResultatEtape
charger_clients(chemin, date_traitement)    -> ResultatEtape
charger_ventes(chemin, date_traitement)     -> ResultatEtape
copier_vers_olap(table, date_traitement)    -> ResultatEtape   # etl2/copier.py
dbt snapshot | dbt run | dbt test  --vars '{"lot": "lotN"}'     # via common.etape.executer_dbt
```
Fichier absent -> `skip`. En-tête inattendu, base injoignable -> exception (`error` + Discord).
Ligne invalide -> rejet, jamais une exception.

## C4 - Environnement
Bases `oltp` (conteneur `novashop-oltp`, port hôte 5433) et `olap` (`novashop-olap`, 5434).
Schémas OLAP : `raw`, `snapshots`, `marts`, `ops`. Rôles `engineer` (propriétaire de tous les
objets, non superutilisateur) et `analyst` (SELECT sur `marts` et `ops`). Utilisateur
technique `etl_runner`. Seul `common/config.py` lit l'environnement.

## C5 - Rejets
`rejets/<table>_<AAAAMMJJTHHMMSS>.csv` = `ligne` + colonnes source brutes + `motif`.
Motifs : `valeur_manquante:<col>`, `format_invalide:<col>`, `date_invalide`, `date_future`,
`email_invalide`, `code_postal_invalide`, `libelle_vide`, `prix_invalide`,
`categorie_inconnue`, `client_inconnu`, `produit_inconnu`, `quantite_invalide`,
`montant_incoherent`, `doublon` (contrôlé après la validité de la ligne).

## C6 - Sortie OLAP
- `snap_clients` (check_cols : nom, prenom, email, telephone, adresse, ville, code_postal,
  date_naissance) et `snap_produits` (libelle, categorie_id, prix) ; jamais `all`.
- `dim_client`, `dim_produit` : `*_sk` = `dbt_scd_id`, `date_debut`, `date_fin`, `est_courant`.
- `dim_categorie`, `dim_date` (`date_id` AAAAMMJJ), `fct_ventes` incrémentale.
- La macro `generate_schema_name` garantit les noms exacts des schémas.

## C7 - Recette
| | Lot 1 | Lot 2 |
|---|---|---|
| clients (traitées / rejetées) | 502 / 2 doublons | 553 / 3 doublons ; 50 insérés, 45 mis à jour |
| catégories | 8 insérées | 1 insérée, 1 mise à jour |
| produits | 80 insérés | 5 insérés, 10 mis à jour |
| ventes | skip | 5 000 insérées |
| dim_client / dim_produit / dim_categorie / fct_ventes | 500 / 80 / 8 / 0 | 595 / 95 / 9 / 5 000 |
| dim_date | 0 | 655 |
| Relance du lot 2 | | 0 mise à jour, 5 000 ventes ignorées, volumes identiques |