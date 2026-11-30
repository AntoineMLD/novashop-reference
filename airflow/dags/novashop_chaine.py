"""DAG de la chaîne NovaShop (§4 à §7) - P3.

Aucune logique métier ici : le DAG appelle les points d'entrée du contrat C3.
pipeline (journal) = dag_id ; etape (journal) = task_id.

Ordre imposé par les clés étrangères :
  determiner_lot -> charger_categories -> charger_produits -> charger_clients -> charger_ventes
  -> copier_raw_* (4 en parallèle) -> dbt_snapshot -> dbt_run -> dbt_test -> publier_journal + chaine_ok
"""
from datetime import datetime, timedelta

from airflow.sdk import Param, dag, task

from common.config import SOURCES_DIR, dernier_lot
from common.etape import alerte_discord, executer_dbt, executer_etape
from etl.charger import (
    charger_categories,
    charger_clients,
    charger_produits,
    charger_ventes,
)
from etl2.copier import TABLES, copier_vers_olap
from ops.sla.publier import publier_journal as _publier_journal

ETL1 = {"categories": charger_categories, "produits": charger_produits,
        "clients": charger_clients, "ventes": charger_ventes}


@dag(
    dag_id="novashop_chaine",
    description="CSV -> OLTP -> OLAP (snapshots dbt) -> journal / SLA",
    schedule="0 6 * * *",              # tous les jours à 6 h ; relancer un lot ne duplique rien
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    params={"lot": Param(None, type=["null", "string"],
                         description="ex. lot1 ; vide = dernier dossier sources/lotN")},
    default_args={
        "owner": "novashop",
        "retries": 1,
        "retry_delay": timedelta(minutes=1),
        "on_failure_callback": alerte_discord,      # alerte Discord : nomme le DAG et la tâche
    },
    tags=["novashop"],
)
def novashop_chaine():

    @task
    def determiner_lot(params=None) -> str:
        lot = params.get("lot") or dernier_lot()
        if not (SOURCES_DIR / lot).is_dir():
            raise FileNotFoundError(f"Dossier introuvable : sources/{lot}")
        print(f"Lot traité : {lot}")
        return lot

    def tache_etl1(table: str):
        @task(task_id=f"charger_{table}")
        def _charger(lot: str, ti=None):
            chemin = SOURCES_DIR / lot / f"{table}.csv"
            res = executer_etape(ti.dag_id, ti.task_id, chemin, f"oltp.public.{table}",
                                 ETL1[table], chemin=chemin)
            print(f"{res.statut} - {res.message}")
        return _charger

    def tache_copie(table: str):
        @task(task_id=f"copier_raw_{table}")
        def _copier(ti=None):
            res = executer_etape(ti.dag_id, ti.task_id, None, f"olap.raw.{table}",
                                 copier_vers_olap, table=table)
            print(f"{res.statut} - {res.message}")
        return _copier

    def tache_dbt(commande: str):
        @task(task_id=f"dbt_{commande}")
        def _dbt(lot: str, ti=None):
            executer_dbt(ti.dag_id, ti.task_id, commande, lot)
        return _dbt

    @task(trigger_rule="all_done")      # s'exécute même si une étape a échoué : le SLA voit l'échec
    def publier_journal():
        _publier_journal()

    @task
    def chaine_ok():
        """Dernière tâche : en échec amont, elle passe en upstream_failed et le run est marqué en échec."""
        print("Chaîne terminée sans erreur")

    lot = determiner_lot()
    etl1 = [tache_etl1(t)(lot) for t in ETL1]
    copies = [tache_copie(t)() for t in TABLES]
    snapshot, run, test = (tache_dbt(c)(lot) for c in ("snapshot", "run", "test"))

    etl1[0] >> etl1[1] >> etl1[2] >> etl1[3] >> copies >> snapshot >> run >> test
    test >> [publier_journal(), chaine_ok()]


novashop_chaine()