"""ETL 2, étape 1 : copie OLTP -> olap.raw (contrat C3 - P2).

Les deux bases sont séparées : dbt ne peut pas lire l'OLTP directement.
On recopie donc chaque table telle quelle dans le schéma raw de l'OLAP.
Le lot étant un état complet, la copie est complète : TRUNCATE + COPY,
dans une transaction (les lecteurs voient l'ancienne ou la nouvelle version).
"""
from datetime import datetime

from common.config import connexion
from common.resultat import ResultatEtape

TABLES = ("categories", "produits", "clients", "ventes")


def _ddl_raw(src, table: str) -> str:
    """CREATE TABLE raw.<table> avec exactement les colonnes et types de l'OLTP (contrat C1)."""
    colonnes = src.execute("""
        SELECT a.attname, format_type(a.atttypid, a.atttypmod)
          FROM pg_attribute a
         WHERE a.attrelid = %s::regclass AND a.attnum > 0 AND NOT a.attisdropped
         ORDER BY a.attnum""", (f"public.{table}",)).fetchall()
    return f"CREATE TABLE IF NOT EXISTS raw.{table} ({', '.join(f'{n} {t}' for n, t in colonnes)})"


def copier_vers_olap(table: str, date_traitement: datetime) -> ResultatEtape:
    if table not in TABLES:
        raise ValueError(f"Table inconnue : {table}")
    with connexion("oltp") as src, connexion("olap") as dst:
        dst.execute(_ddl_raw(src, table))
        dst.execute(f"TRUNCATE raw.{table}")
        with src.cursor().copy(f"COPY public.{table} TO STDOUT") as lecture, \
             dst.cursor().copy(f"COPY raw.{table} FROM STDIN") as ecriture:
            for bloc in lecture:
                ecriture.write(bloc)
        n_src = src.execute(f"SELECT count(*) FROM public.{table}").fetchone()[0]
        n_dst = dst.execute(f"SELECT count(*) FROM raw.{table}").fetchone()[0]
        if n_src != n_dst:
            raise RuntimeError(f"Copie incomplète de {table} : {n_src} lignes OLTP, {n_dst} dans raw")
    return ResultatEtape(f"olap.raw.{table}", n_src, 0, "ok", f"copiées={n_dst}")