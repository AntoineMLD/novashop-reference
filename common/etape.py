"""Enveloppe d'exécution des étapes (contrat C2/C3 - P3).

Le code métier (etl/, etl2/) ne journalise pas : il renvoie un ResultatEtape.
Ici on chronomètre, on journalise TOUJOURS (même en cas d'exception) et on
laisse remonter l'erreur pour qu'Airflow marque la tâche en échec -> alerte Discord.
"""
import json
import os
import subprocess
import urllib.request
from collections.abc import Callable
from pathlib import Path

from common.config import DBT_BIN, DBT_DIR, chemin_relatif, maintenant
from common.logging_etl import log_dbt, log_etape
from common.resultat import ResultatEtape


class EtapeEnErreur(RuntimeError):
    pass


def executer_etape(pipeline: str, etape: str, fichier_entree: Path | None, cible: str,
                   fonction: Callable[..., ResultatEtape], **kwargs) -> ResultatEtape:
    debut = maintenant()
    try:
        res = fonction(**kwargs, date_traitement=debut)
    except Exception as e:
        log_etape(pipeline, etape, chemin_relatif(fichier_entree), cible, debut, maintenant(),
                  0, 0, "error", f"{type(e).__name__}: {e}")
        raise
    log_etape(pipeline, etape, chemin_relatif(fichier_entree), res.cible, debut, maintenant(),
              res.lignes_traitees, res.lignes_rejetees, res.statut, res.message)
    return res


def executer_dbt(pipeline: str, etape: str, commande: str, lot: str) -> None:
    """Lance `dbt <commande>`, journalise chaque nœud, lève une erreur si dbt échoue."""
    debut = maintenant()
    args = [DBT_BIN, commande, "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR),
            "--vars", json.dumps({"lot": lot})]
    proc = subprocess.run(args, capture_output=True, text=True, cwd=DBT_DIR, check=False)
    print(proc.stdout[-20000:], proc.stderr[-5000:])
    run_results = DBT_DIR / "target" / "run_results.json"
    echecs = 0
    if run_results.exists() and run_results.stat().st_mtime >= debut.timestamp() - 1:
        echecs = log_dbt(pipeline, etape, run_results)
    if proc.returncode != 0:
        if echecs == 0:   # dbt a planté avant d'exécuter un nœud (compilation, connexion...)
            derniere = [l for l in proc.stdout.splitlines() if l.strip()][-3:]
            log_etape(pipeline, etape, "", f"dbt {commande}", debut, maintenant(), 0, 0, "error",
                      " | ".join(derniere))
        raise EtapeEnErreur(f"dbt {commande} a échoué (code {proc.returncode}, {echecs} nœud(s) en erreur)")


def alerte_discord(context) -> None:
    """on_failure_callback Airflow : nomme le pipeline (dag_id) et l'étape (task_id)."""
    ti = context["ti"]
    texte = (f":rotating_light: **NovaShop** - échec du pipeline `{ti.dag_id}` "
             f"à l'étape `{ti.task_id}`\n"
             f"Run : `{context.get('run_id', '')}`  |  Tentative : {ti.try_number}\n"
             f"Erreur : {context.get('exception')}")
    url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not url:
        print("[ALERTE DISCORD non envoyée : DISCORD_WEBHOOK_URL vide]\n" + texte)
        return
    # Discord limite un message à 2000 caractères et refuse le User-Agent par défaut de urllib (erreur 403 / 1010)
    requete = urllib.request.Request(
        url, data=json.dumps({"content": texte[:1900]}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "NovaShop-alertes/1.0"})
    with urllib.request.urlopen(requete, timeout=10) as reponse:
        print(f"Alerte Discord envoyée (HTTP {reponse.status})")


alerte_slack = alerte_discord   # ancien nom, conservé pour les DAG écrits avec alerte_slack
