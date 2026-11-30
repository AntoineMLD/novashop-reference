"""Seul endroit qui lit l'environnement (contrat C4 - P3).

Personne d'autre n'écrit de chaîne de connexion ni de chemin en dur.
"""
import os
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import psycopg

NOVASHOP_HOME = Path(os.environ.get("NOVASHOP_HOME", Path(__file__).resolve().parents[1]))
SOURCES_DIR = NOVASHOP_HOME / "sources"
REJETS_DIR = NOVASHOP_HOME / "rejets"
LOG_PATH = NOVASHOP_HOME / "logs" / "etl_log.csv"
DBT_DIR = NOVASHOP_HOME / "dbt"
DBT_BIN = os.environ.get("DBT_BIN", "dbt")
FUSEAU = ZoneInfo(os.environ.get("TZ", "Europe/Paris"))


def maintenant() -> datetime:
    """Horodatage avec fuseau, précision à la seconde."""
    return datetime.now(FUSEAU).replace(microsecond=0)


def connexion(base: str) -> psycopg.Connection:
    """Connexion à 'oltp' ou 'olap' avec l'utilisateur technique (rôle engineer)."""
    prefixe = base.upper()
    return psycopg.connect(
        host=os.environ[f"{prefixe}_HOST"],
        port=os.environ.get(f"{prefixe}_PORT", "5432"),
        dbname=os.environ[f"{prefixe}_DB"],
        user=os.environ["ETL_USER"],
        password=os.environ["ETL_PASSWORD"],
        application_name="novashop",
    )


def chemin_relatif(chemin: Path | str | None) -> str:
    """Chemin tel qu'écrit dans le journal : relatif à NOVASHOP_HOME."""
    if chemin is None:
        return ""
    chemin = Path(chemin)
    try:
        return chemin.resolve().relative_to(NOVASHOP_HOME.resolve()).as_posix()
    except ValueError:
        return chemin.as_posix()


def dernier_lot() -> str:
    """Dossier sources/lotN au N le plus grand."""
    lots = [p.name for p in SOURCES_DIR.iterdir() if p.is_dir() and re.fullmatch(r"lot\d+", p.name)]
    if not lots:
        raise FileNotFoundError(f"Aucun dossier lotN dans {SOURCES_DIR}")
    return max(lots, key=lambda nom: int(nom[3:]))