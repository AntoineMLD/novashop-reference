"""Maintenance hebdomadaire (§1 : exploiter le service) - P3.

- VACUUM ANALYZE des deux bases (statistiques à jour, espace récupéré)
- purge des fichiers de rejets de plus de 30 jours
Chaque action écrit une ligne dans le journal (pipeline = novashop_maintenance).
"""
import time
from datetime import datetime

from airflow.sdk import dag, task

from common.config import REJETS_DIR, connexion
from common.etape import alerte_slack, executer_etape
from common.resultat import ResultatEtape


def vacuum(base: str, date_traitement) -> ResultatEtape:
    with connexion(base) as conn:
        conn.autocommit = True                      # VACUUM interdit dans une transaction
        tables = conn.execute("""
            SELECT schemaname || '.' || relname FROM pg_stat_user_tables
            WHERE schemaname NOT IN ('pg_catalog', 'information_schema')""").fetchall()
        for (table,) in tables:
            conn.execute(f"VACUUM (ANALYZE) {table}")
    return ResultatEtape(f"{base}", len(tables), 0, "ok", f"VACUUM ANALYZE sur {len(tables)} tables")


def purger_rejets(date_traitement, jours: int = 30) -> ResultatEtape:
    limite = time.time() - jours * 86400
    anciens = [f for f in REJETS_DIR.glob("*.csv") if f.stat().st_mtime < limite]
    for f in anciens:
        f.unlink()
    return ResultatEtape("rejets/", len(anciens), 0, "ok", f"{len(anciens)} fichier(s) de rejets > {jours} j supprimé(s)")


@dag(dag_id="novashop_maintenance", schedule="0 4 * * 0", start_date=datetime(2026, 1, 1),
     catchup=False, default_args={"on_failure_callback": alerte_slack}, tags=["novashop"])
def novashop_maintenance():

    @task
    def vacuum_oltp(ti=None):
        executer_etape(ti.dag_id, ti.task_id, None, "oltp", vacuum, base="oltp")

    @task
    def vacuum_olap(ti=None):
        executer_etape(ti.dag_id, ti.task_id, None, "olap", vacuum, base="olap")

    @task
    def purge_rejets(ti=None):
        executer_etape(ti.dag_id, ti.task_id, None, "rejets/", purger_rejets)

    [vacuum_oltp(), vacuum_olap(), purge_rejets()]


novashop_maintenance()
