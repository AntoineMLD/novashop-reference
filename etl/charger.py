"""ETL 1 : CSV -> OLTP (§4) - points d'entrée du contrat C3 - P1.

Une fonction par fichier. Chacune reçoit le chemin du CSV et la date_traitement
(fournie par l'appelant), écrit les rejets, charge l'OLTP dans UNE transaction
et renvoie un ResultatEtape. Elle ne journalise pas (c'est common/etape.py).
"""
from datetime import datetime
from pathlib import Path

from common.config import REJETS_DIR, chemin_relatif, connexion
from common.resultat import ResultatEtape
from etl.nettoyage import (COLONNES, lire_csv, valider_categories, valider_clients,
                           valider_produits, valider_ventes)


# --------------------------------------------------------------------- outils
def _absent(chemin: Path, table: str) -> ResultatEtape | None:
    if chemin.exists():
        return None
    return ResultatEtape(f"oltp.public.{table}", 0, 0, "skip", f"fichier absent : {chemin_relatif(chemin)}")


def _ecrire_rejets(table: str, rejets, date_traitement: datetime) -> None:
    if len(rejets) == 0:
        return
    REJETS_DIR.mkdir(parents=True, exist_ok=True)
    rejets.to_csv(REJETS_DIR / f"{table}_{date_traitement:%Y%m%dT%H%M%S}.csv", index=False, encoding="utf-8")


def _copier_temp(cur, table: str, lignes: list[dict], date_traitement: datetime) -> list[str]:
    """Charge les lignes valides dans une table temporaire calquée sur la table cible."""
    colonnes = COLONNES[table]
    cur.execute(f"CREATE TEMP TABLE tmp_{table} (LIKE {table}) ON COMMIT DROP")
    with cur.copy(f"COPY tmp_{table} ({', '.join(colonnes)}, date_traitement) FROM STDIN") as copie:
        for l in lignes:
            copie.write_row([l[c] for c in colonnes] + [date_traitement])
    return colonnes


def _upsert(table: str, cle: str, lignes: list[dict], date_traitement: datetime) -> tuple[int, int]:
    """INSERT ... ON CONFLICT DO UPDATE, uniquement si une valeur a changé
    ET si la ligne reçue n'est pas plus ancienne que celle en base (rejouer un vieux lot
    ne fait pas revenir en arrière).

    Renvoie (insérées, mises à jour). Les lignes identiques ne sont pas touchées :
    leur date_traitement reste celle du lot qui les a apportées.
    """
    with connexion("oltp") as conn, conn.cursor() as cur:
        colonnes = _copier_temp(cur, table, lignes, date_traitement)
        autres = [c for c in colonnes if c != cle]
        cur.execute(f"""
            INSERT INTO {table} AS t ({', '.join(colonnes)}, date_traitement)
            SELECT {', '.join(colonnes)}, date_traitement FROM tmp_{table}
            ON CONFLICT ({cle}) DO UPDATE
               SET {', '.join(f'{c} = EXCLUDED.{c}' for c in autres)},
                   date_traitement = EXCLUDED.date_traitement
             WHERE ({', '.join(f't.{c}' for c in autres)})
                   IS DISTINCT FROM ({', '.join(f'EXCLUDED.{c}' for c in autres)})
               AND EXCLUDED.updated_at >= t.updated_at
            RETURNING (xmax = 0) AS insere""")
        resultats = [r[0] for r in cur.fetchall()]
    return sum(resultats), len(resultats) - sum(resultats)


def _resultat(table, brut, valides, rejets, inserees, maj) -> ResultatEtape:
    inchangees = len(valides) - inserees - maj
    return ResultatEtape(f"oltp.public.{table}", len(brut), len(rejets), "ok",
                         f"insérées={inserees} maj={maj} inchangées={inchangees} rejetées={len(rejets)}")


def _ids(requete: str) -> set[int]:
    with connexion("oltp") as conn:
        return {r[0] for r in conn.execute(requete)}


# ------------------------------------------------------------ points d'entrée
def charger_categories(chemin: Path, date_traitement: datetime) -> ResultatEtape:
    if skip := _absent(chemin, "categories"):
        return skip
    brut = lire_csv(chemin, "categories")
    valides, rejets = valider_categories(brut)
    _ecrire_rejets("categories", rejets, date_traitement)
    ins, maj = _upsert("categories", "categorie_id", valides, date_traitement)
    return _resultat("categories", brut, valides, rejets, ins, maj)


def charger_produits(chemin: Path, date_traitement: datetime) -> ResultatEtape:
    if skip := _absent(chemin, "produits"):
        return skip
    brut = lire_csv(chemin, "produits")
    valides, rejets = valider_produits(brut, _ids("SELECT categorie_id FROM categories"))
    _ecrire_rejets("produits", rejets, date_traitement)
    ins, maj = _upsert("produits", "produit_id", valides, date_traitement)
    return _resultat("produits", brut, valides, rejets, ins, maj)


def charger_clients(chemin: Path, date_traitement: datetime) -> ResultatEtape:
    if skip := _absent(chemin, "clients"):
        return skip
    brut = lire_csv(chemin, "clients")
    valides, rejets = valider_clients(brut)
    # RGPD : un client effacé n'est jamais réimporté (et n'est pas écrit dans les rejets)
    effaces = _ids("SELECT client_id FROM rgpd_effacements")
    valides = [v for v in valides if v["client_id"] not in effaces]
    _ecrire_rejets("clients", rejets, date_traitement)
    ins, maj = _upsert("clients", "client_id", valides, date_traitement)
    res = _resultat("clients", brut, valides, rejets, ins, maj)
    if ignores := len(brut) - len(rejets) - len(valides):
        res.message += f" ignorés_rgpd={ignores}"
    return res


def charger_ventes(chemin: Path, date_traitement: datetime) -> ResultatEtape:
    if skip := _absent(chemin, "ventes"):
        return skip
    brut = lire_csv(chemin, "ventes")
    with connexion("oltp") as conn:
        prix = dict(conn.execute("SELECT produit_id, prix FROM produits").fetchall())
    valides, rejets = valider_ventes(brut, _ids("SELECT client_id FROM clients"), prix,
                                     date_traitement.date())
    _ecrire_rejets("ventes", rejets, date_traitement)
    with connexion("oltp") as conn, conn.cursor() as cur:
        colonnes = _copier_temp(cur, "ventes", valides, date_traitement)
        cur.execute(f"""
            INSERT INTO ventes ({', '.join(colonnes)}, date_traitement)
            SELECT {', '.join(colonnes)}, date_traitement FROM tmp_ventes
            ON CONFLICT (vente_id) DO NOTHING""")      # relance : une vente déjà présente est ignorée
        inserees = cur.rowcount
    ignorees = len(valides) - inserees
    return ResultatEtape("oltp.public.ventes", len(brut), len(rejets), "ok",
                         f"insérées={inserees} ignorées={ignorees} (déjà présentes) rejetées={len(rejets)}")