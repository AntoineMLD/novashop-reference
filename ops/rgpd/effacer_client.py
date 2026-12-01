"""Droit à l'effacement (RGPD art. 17) - anonymise un client partout où il est stocké.

    docker compose exec airflow python -m ops.rgpd.effacer_client 42

1. OLTP : le client est anonymisé et inscrit dans rgpd_effacements (l'ETL ne le réimportera pas).
2. OLAP : anonymisé dans raw.clients et dans TOUTES les versions de snapshots.snap_clients.
3. dim_client est reconstruite au prochain `dbt run` (lancé ici directement).
Les ventes sont conservées (obligation comptable) mais rattachées à un client anonyme.
Les sauvegardes contenant encore le client disparaissent avec la rotation (14 jours au plus).
"""
import sys

from common.config import connexion, maintenant
from common.etape import executer_dbt
from common.logging_etl import log_etape

ANONYMISATION = """
    nom = 'ANONYME', prenom = 'Anonyme',
    email = 'anonyme-' || client_id || '@invalid.local',
    telephone = NULL, adresse = 'ANONYMISÉ', date_naissance = DATE '1900-01-01'
"""


def effacer(client_id: int) -> None:
    debut = maintenant()
    with connexion("oltp") as oltp:
        oltp.execute("INSERT INTO rgpd_effacements (client_id) VALUES (%s) ON CONFLICT DO NOTHING", (client_id,))
        n_oltp = oltp.execute(f"UPDATE clients SET {ANONYMISATION} WHERE client_id = %s", (client_id,)).rowcount
    with connexion("olap") as olap:
        n_raw = olap.execute(f"UPDATE raw.clients SET {ANONYMISATION} WHERE client_id = %s", (client_id,)).rowcount
        n_snap = olap.execute(f"UPDATE snapshots.snap_clients SET {ANONYMISATION} WHERE client_id = %s",
                              (client_id,)).rowcount
    executer_dbt("rgpd", "dbt_run", "run", "")
    message = f"client {client_id} anonymisé : oltp={n_oltp} raw={n_raw} versions_snapshot={n_snap}"
    log_etape("rgpd", "effacement", "", "oltp.clients+olap.snapshots", debut, maintenant(), n_oltp, 0, "ok", message)
    print(message)


if __name__ == "__main__":
    effacer(int(sys.argv[1]))