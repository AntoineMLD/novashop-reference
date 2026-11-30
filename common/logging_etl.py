"""Journal des traitements etl_log.csv (§7, contrat C2 - P3)."""
import csv
import fcntl
import json
import os
from datetime import datetime
from pathlib import Path

from common.config import FUSEAU, LOG_PATH

COLONNES = [
    "date_traitement", "pipeline", "etape", "fichier_entree", "cible",
    "heure_debut", "heure_fin", "duree_s",
    "lignes_traitees", "lignes_rejetees", "statut", "message",
]


def log_etape(pipeline: str, etape: str, fichier_entree: str, cible: str,
              heure_debut: datetime, heure_fin: datetime,
              lignes_traitees: int, lignes_rejetees: int,
              statut: str, message: str, log_path: Path = LOG_PATH) -> None:
    """Ajoute une ligne au journal (crée le fichier et l'en-tête s'il n'existe pas)."""
    if statut not in ("ok", "skip", "error"):
        raise ValueError(f"statut invalide : {statut}")
    ligne = {
        "date_traitement": heure_debut.isoformat(),
        "pipeline": pipeline,
        "etape": etape,
        "fichier_entree": fichier_entree or "",
        "cible": cible,
        "heure_debut": heure_debut.isoformat(),
        "heure_fin": heure_fin.isoformat(),
        "duree_s": f"{(heure_fin - heure_debut).total_seconds():.3f}",
        "lignes_traitees": int(lignes_traitees),
        "lignes_rejetees": int(lignes_rejetees),
        "statut": statut,
        "message": " ".join(str(message).split())[:500],
    }
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "a", newline="", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)          # plusieurs tâches Airflow peuvent écrire en même temps
        try:
            if f.tell() == 0:
                csv.writer(f, lineterminator="\n").writerow(COLONNES)
                os.chmod(log_path, 0o666)      # le conteneur de sauvegarde écrit aussi dans ce fichier
            csv.DictWriter(f, fieldnames=COLONNES, lineterminator="\n").writerow(ligne)
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def log_dbt(pipeline: str, etape: str, run_results: Path) -> int:
    """Une ligne de journal par modèle / snapshot / test, lue dans target/run_results.json.

    Renvoie le nombre de nœuds en échec.
    """
    donnees = json.loads(Path(run_results).read_text(encoding="utf-8"))
    echecs = 0
    for r in donnees.get("results", []):
        # unique_id = "model.novashop.dim_client" ou "test.novashop.unique_dim_client_client_sk.1a2b3c"
        type_noeud, _, nom = r["unique_id"].split(".")[:3]
        schema = {"snapshot": "snapshots", "model": "marts"}.get(type_noeud, "tests")
        timing = [t for t in r.get("timing", []) if t.get("name") == "execute"] or r.get("timing", [])
        debut = datetime.fromisoformat(timing[0]["started_at"].replace("Z", "+00:00")) if timing else None
        fin = datetime.fromisoformat(timing[-1]["completed_at"].replace("Z", "+00:00")) if timing else None
        if debut is None:
            debut = fin = datetime.fromisoformat(donnees["metadata"]["generated_at"].replace("Z", "+00:00"))
        statut = {"success": "ok", "pass": "ok", "skipped": "skip"}.get(r["status"], "error")
        echecs += statut == "error"
        reponse = r.get("adapter_response") or {}
        if type_noeud == "test":     # un test dbt renvoie les lignes en défaut : ce sont des rejets
            lignes, rejets = 0, r.get("failures") or 0
        else:
            lignes, rejets = reponse.get("rows_affected") or 0, 0
        log_etape(pipeline, etape, "", f"olap.{schema}.{nom}", debut.astimezone(FUSEAU), fin.astimezone(FUSEAU),
                  lignes, rejets, statut, r.get("message") or r["status"])
    return echecs