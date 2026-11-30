"""Lance toute la chaîne SANS Airflow (tests pendant le développement) - P3.

    docker compose exec airflow python -m common.chaine lot1
    docker compose exec airflow python -m common.chaine lot2 --jusqua etl1

Mêmes étapes, même ordre et même journal que le DAG, avec pipeline = "manuel".
"""
import argparse

from common.config import SOURCES_DIR, dernier_lot
from common.etape import executer_dbt, executer_etape
from etl.charger import (
    charger_categories,
    charger_clients,
    charger_produits,
    charger_ventes,
)
from etl2.copier import TABLES, copier_vers_olap

ETL1 = [("categories", charger_categories), ("produits", charger_produits),
        ("clients", charger_clients), ("ventes", charger_ventes)]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("lot", nargs="?", help="ex. lot1 (défaut : le dernier lot)")
    parser.add_argument("--jusqua", choices=["etl1", "raw", "dbt"], default="dbt")
    args = parser.parse_args()
    lot = args.lot or dernier_lot()
    print(f"=== Chaîne NovaShop - {lot} ===")

    for table, fonction in ETL1:
        chemin = SOURCES_DIR / lot / f"{table}.csv"
        res = executer_etape("manuel", f"charger_{table}", chemin, f"oltp.public.{table}",
                             fonction, chemin=chemin)
        print(f"charger_{table:<11} {res.statut:<5} {res.message}")
    if args.jusqua == "etl1":
        return

    for table in TABLES:
        res = executer_etape("manuel", f"copier_raw_{table}", None, f"olap.raw.{table}",
                             copier_vers_olap, table=table)
        print(f"copier_raw_{table:<9} {res.statut:<5} {res.message}")
    if args.jusqua == "raw":
        return

    for commande in ("snapshot", "run", "test"):
        executer_dbt("manuel", f"dbt_{commande}", commande, lot)
        print(f"dbt_{commande:<15} ok")


if __name__ == "__main__":
    main()