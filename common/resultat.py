"""Type de retour commun de toutes les étapes (contrat C3)."""
from dataclasses import dataclass
from typing import Literal


@dataclass
class ResultatEtape:
    cible: str                              # ex. "oltp.public.clients"
    lignes_traitees: int                    # lignes de données lues (hors en-tête)
    lignes_rejetees: int                    # lignes écrites dans rejets/ (doublons compris)
    statut: Literal["ok", "skip"] = "ok"    # jamais "error" : en cas d'erreur on lève une exception
    message: str = ""
