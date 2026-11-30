"""Publie le journal dans l'OLAP (ops.etl_log) et recrée les vues SLA - P3.

    docker compose exec airflow python -m ops.sla.publier
"""
from pathlib import Path

from common.config import LOG_PATH, connexion

DDL = """
CREATE TABLE IF NOT EXISTS ops.etl_log (
    date_traitement  TIMESTAMPTZ,
    pipeline         TEXT,
    etape            TEXT,
    fichier_entree   TEXT,
    cible            TEXT,
    heure_debut      TIMESTAMPTZ,
    heure_fin        TIMESTAMPTZ,
    duree_s          NUMERIC(12,3),
    lignes_traitees  INTEGER,
    lignes_rejetees  INTEGER,
    statut           TEXT,
    message          TEXT
)"""


def publier_journal() -> int:
    with connexion("olap") as conn, conn.cursor() as cur:
        cur.execute(DDL)
        cur.execute("TRUNCATE ops.etl_log")
        if LOG_PATH.exists():
            with open(LOG_PATH, "rb") as f, cur.copy(
                    "COPY ops.etl_log FROM STDIN WITH (FORMAT csv, HEADER true)") as copie:
                while bloc := f.read(65536):
                    copie.write(bloc)
        cur.execute((Path(__file__).parent / "sla.sql").read_text(encoding="utf-8"))
        n = cur.execute("SELECT count(*) FROM ops.etl_log").fetchone()[0]
    print(f"ops.etl_log : {n} lignes publiées, vues SLA à jour")
    return n


if __name__ == "__main__":
    publier_journal()