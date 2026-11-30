"""Règles de nettoyage et de validation de l'ETL 1 (§4) - P1.

Fonctions PURES : pas de base de données, pas de fichier écrit.
Chaque fonction valider_xxx(brut, ...) renvoie (valides, rejets) :
  - valides : liste de dicts aux types Python définitifs, prête pour l'OLTP ;
  - rejets  : DataFrame = colonne `ligne` + colonnes source BRUTES + colonne `motif`.
Une ligne invalide n'est JAMAIS une exception : c'est un rejet (contrat C5).
"""
import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

import pandas as pd

COLONNES = {
    "categories": ["categorie_id", "libelle", "updated_at"],
    "produits": ["produit_id", "libelle", "categorie_id", "prix", "updated_at"],
    "clients": ["client_id", "nom", "prenom", "email", "telephone", "adresse", "ville",
                "code_postal", "date_naissance", "updated_at"],
    "ventes": ["vente_id", "date_vente", "client_id", "produit_id", "quantite", "montant"],
}

EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}$")
CODE_POSTAL_RE = re.compile(r"^\d{5}$")
CENTIME = Decimal("0.01")


# --------------------------------------------------------------------- lecture
def lire_csv(chemin: Path, table: str) -> pd.DataFrame:
    """Lit tout en texte (le 0 des codes postaux est conservé), vérifie l'en-tête."""
    brut = pd.read_csv(chemin, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    if list(brut.columns) != COLONNES[table]:
        # En-tête inattendu = fichier inexploitable : c'est une ERREUR (alerte Discord), pas un rejet
        raise ValueError(f"En-tête inattendu dans {chemin.name} : {list(brut.columns)} "
                         f"(attendu : {COLONNES[table]})")
    brut.insert(0, "ligne", range(2, len(brut) + 2))   # numéro de ligne dans le fichier source
    return brut


# --------------------------------------------------------------------- outils
def _espaces(v: str) -> str:
    """Retire les espaces en début/fin et les espaces multiples."""
    return " ".join(v.split())


def _entier(v: str) -> int | None:
    return int(v) if re.fullmatch(r"-?\d+", v) else None


def _date(v: str) -> date | None:
    try:
        return datetime.strptime(v, "%Y-%m-%d").date()
    except ValueError:
        return None


def _horodatage(v: str) -> datetime | None:
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(v, fmt)
        except ValueError:
            pass
    return None


def _decimal(v: str) -> Decimal | None:
    try:
        d = Decimal(v.replace(",", "."))
    except InvalidOperation:
        return None
    return d if d.is_finite() else None


def _prenom(v: str) -> str:
    """'jEAN-pierre' -> 'Jean-Pierre' (initiale majuscule, y compris après un tiret)."""
    return re.sub(r"(^|[\s-])(\w)", lambda m: m.group(1) + m.group(2).upper(), _espaces(v).lower())


def _manquante(r: dict, colonnes: list[str]) -> str | None:
    for c in colonnes:
        if r[c] == "":
            return f"valeur_manquante:{c}"
    return None


def _appliquer(brut: pd.DataFrame, valider_ligne, cle: str, tri: str | None):
    """Valide ligne à ligne puis dédoublonne sur `cle` (on garde le `tri` le plus récent)."""
    bruts = {}
    valides, rejets = [], []
    for rec in brut.to_dict("records"):
        bruts[rec["ligne"]] = rec
        r = {k: v.strip() if isinstance(v, str) else v for k, v in rec.items()}
        motif, valeurs = valider_ligne(r)
        if motif:
            rejets.append({**rec, "motif": motif})
        else:
            valides.append({"ligne": rec["ligne"], **valeurs})

    # Dédoublonnage : le plus récent d'abord, à égalité la première ligne du fichier
    if tri:
        valides.sort(key=lambda v: v["ligne"])
        valides.sort(key=lambda v: v[tri], reverse=True)
    gardes, vus = [], set()
    for v in valides:
        if v[cle] in vus:
            rejets.append({**bruts[v["ligne"]], "motif": "doublon"})
        else:
            vus.add(v[cle])
            gardes.append(v)
    gardes.sort(key=lambda v: v["ligne"])
    for v in gardes:
        del v["ligne"]

    colonnes_rejets = list(brut.columns) + ["motif"]
    rejets_df = pd.DataFrame(rejets, columns=colonnes_rejets).sort_values("ligne", ignore_index=True)
    return gardes, rejets_df


# ----------------------------------------------------------------- catégories
def valider_categories(brut: pd.DataFrame):
    def ligne(r):
        if m := _manquante(r, ["categorie_id", "updated_at"]):
            return m, None
        cid = _entier(r["categorie_id"])
        if cid is None:
            return "format_invalide:categorie_id", None
        maj = _horodatage(r["updated_at"])
        if maj is None:
            return "date_invalide", None
        libelle = _espaces(r["libelle"])
        if not libelle:
            return "libelle_vide", None
        return None, {"categorie_id": cid, "libelle": libelle, "updated_at": maj}

    return _appliquer(brut, ligne, cle="categorie_id", tri="updated_at")


# ------------------------------------------------------------------- produits
def valider_produits(brut: pd.DataFrame, categories_existantes: set[int]):
    def ligne(r):
        if m := _manquante(r, ["produit_id", "libelle", "categorie_id", "prix", "updated_at"]):
            return m, None
        pid, cid = _entier(r["produit_id"]), _entier(r["categorie_id"])
        if pid is None:
            return "format_invalide:produit_id", None
        if cid is None:
            return "format_invalide:categorie_id", None
        maj = _horodatage(r["updated_at"])
        if maj is None:
            return "date_invalide", None
        prix = _decimal(r["prix"])
        if prix is None or prix <= 0:
            return "prix_invalide", None
        prix = prix.quantize(CENTIME, rounding=ROUND_HALF_UP)
        if prix <= 0:
            return "prix_invalide", None
        if cid not in categories_existantes:
            return "categorie_inconnue", None
        return None, {"produit_id": pid, "libelle": _espaces(r["libelle"]), "categorie_id": cid,
                      "prix": prix, "updated_at": maj}

    return _appliquer(brut, ligne, cle="produit_id", tri="updated_at")


# -------------------------------------------------------------------- clients
def valider_clients(brut: pd.DataFrame):
    obligatoires = ["client_id", "nom", "prenom", "email", "adresse", "ville",
                    "code_postal", "date_naissance", "updated_at"]

    def ligne(r):
        if m := _manquante(r, obligatoires):
            return m, None
        cid = _entier(r["client_id"])
        if cid is None:
            return "format_invalide:client_id", None
        naissance, maj = _date(r["date_naissance"]), _horodatage(r["updated_at"])
        if naissance is None or maj is None:
            return "date_invalide", None
        email = r["email"].lower()                       # minuscules AVANT la validation
        if not EMAIL_RE.match(email):
            return "email_invalide", None
        if not CODE_POSTAL_RE.match(r["code_postal"]):
            return "code_postal_invalide", None
        return None, {
            "client_id": cid,
            "nom": _espaces(r["nom"]).upper(),
            "prenom": _prenom(r["prenom"]),
            "email": email,
            "telephone": _espaces(r["telephone"]) or None,  # chaîne vide -> NULL, la ligne est gardée
            "adresse": _espaces(r["adresse"]),
            "ville": _espaces(r["ville"]),
            "code_postal": r["code_postal"],
            "date_naissance": naissance,
            "updated_at": maj,
        }

    return _appliquer(brut, ligne, cle="client_id", tri="updated_at")


# --------------------------------------------------------------------- ventes
def valider_ventes(brut: pd.DataFrame, clients_existants: set[int],
                   prix_produits: dict[int, Decimal], aujourd_hui: date):
    def ligne(r):
        if m := _manquante(r, COLONNES["ventes"]):
            return m, None
        vid, cid, pid = _entier(r["vente_id"]), _entier(r["client_id"]), _entier(r["produit_id"])
        for nom, val in (("vente_id", vid), ("client_id", cid), ("produit_id", pid)):
            if val is None:
                return f"format_invalide:{nom}", None
        jour = _date(r["date_vente"])
        if jour is None:
            return "date_invalide", None
        if jour > aujourd_hui:
            return "date_future", None
        if cid not in clients_existants:
            return "client_inconnu", None
        if pid not in prix_produits:
            return "produit_inconnu", None
        quantite = _entier(r["quantite"])
        if quantite is None or quantite <= 0:
            return "quantite_invalide", None
        montant = _decimal(r["montant"])
        if montant is None:
            return "format_invalide:montant", None
        if abs(montant - quantite * prix_produits[pid]) > CENTIME:
            return "montant_incoherent", None
        return None, {"vente_id": vid, "date_vente": jour, "client_id": cid, "produit_id": pid,
                      "quantite": quantite, "montant": montant.quantize(CENTIME, rounding=ROUND_HALF_UP)}

    return _appliquer(brut, ligne, cle="vente_id", tri=None)