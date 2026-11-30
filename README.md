# NovaShop - chaîne de données

CSV -> **OLTP** (PostgreSQL) -> **OLAP** (PostgreSQL, schéma en flocon, historisation dbt)
orchestré par **Airflow**, journalisé, alerté sur **Slack**, sauvegardé par **cron + pg_dump**,
suivi par un tableau de bord **SLA** (Grafana).

| Couche | Responsable | Dossiers |
|--------|-------------|----------|
| P1 - Ingestion (ETL 1) | Melody | `sql/oltp/`, `etl/`, `tests/` |
| P2 - Entrepôt (ETL 2, dbt) | Antoine | `etl2/`, `dbt/` |
| P3 - Plateforme & exploitation | Elie | `common/`, `airflow/`, `infra/`, `ops/`, `docker-compose.yml` |

## Démarrage

Prérequis : Docker Desktop (8 Go de RAM conseillés), Git.

```bash
cp .env.example .env                          # puis changer les mots de passe
cp ops/backups/pgpass.example .pgpass         # puis y mettre la valeur de ETL_PASSWORD
docker compose up -d --build                  # 3 à 5 min la première fois
```

Les lots livrés sont dans `arrivees/`. `sources/` est la zone d'arrivée surveillée par la
chaîne : pour simuler la livraison d'un lot, on le copie dedans.

```bash
cp -r arrivees/lot1 sources/
```

| Service | Adresse |
|---------|---------|
| Airflow | http://localhost:8080 (DAG `novashop_chaine`) |
| Grafana (SLA) | http://localhost:3000 |
| OLTP | `localhost:5433`, base `oltp` |
| OLAP | `localhost:5434`, base `olap` |

## Commandes utiles

```bash
# Chaîne complète sur un lot, sans Airflow
docker compose exec airflow python -m common.chaine lot1

# Chaîne via Airflow (ou bouton « Trigger » dans l'interface)
docker compose exec airflow airflow dags trigger novashop_chaine -c '{"lot":"lot2"}'

# Tests des règles de nettoyage
docker compose exec airflow pytest -q tests

# Vérification des droits (§8)
docker compose exec olap bash /novashop/ops/acces/verifier_droits.sh

# Sauvegardes (§9)
docker compose exec backup sauvegarde.sh complete
docker compose exec backup sauvegarde.sh partielle
docker compose exec backup test_restauration.sh

# Repartir de zéro (efface les bases !)
docker compose down -v && docker compose up -d
```

## Documentation

- [docs/architecture.md](docs/architecture.md) - architecture, modèle OLTP / OLAP, historisation
- [docs/contrats.md](docs/contrats.md) - contrats d'interface entre les trois couches
- [docs/exploitation.md](docs/exploitation.md) - runbook : lancer, surveiller, sauvegarder, restaurer
- [docs/sla.md](docs/sla.md) - SLA, SLO, SLI et indicateurs
- [docs/rgpd.md](docs/rgpd.md) - données personnelles et droit à l'effacement

- Elie : membre de l'equipe