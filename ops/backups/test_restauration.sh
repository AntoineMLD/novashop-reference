#!/bin/sh
# Vérifie qu'une sauvegarde se restaure VRAIMENT :
# restaure la dernière sauvegarde complète dans une base jetable, compare les volumes
# avec la base OLAP, puis supprime la base jetable.
#   docker compose exec backup test_restauration.sh [fichier.dump]
set -eu
. /etc/sauvegarde.env
FICHIER="${1:-$(ls -1t /backups/complete/*.dump 2>/dev/null | head -n 1)}"
[ -n "$FICHIER" ] || { echo "Aucune sauvegarde complète trouvée"; exit 1; }
BASE_TEST=olap_restauration_test
PSQL="psql -h $OLAP_HOST -p $OLAP_PORT -U $ETL_USER -v ON_ERROR_STOP=1 -At"

echo "Restauration de $FICHIER dans $BASE_TEST..."
dropdb  -h "$OLAP_HOST" -p "$OLAP_PORT" -U "$ETL_USER" --if-exists "$BASE_TEST"
createdb -h "$OLAP_HOST" -p "$OLAP_PORT" -U "$ETL_USER" "$BASE_TEST"
pg_restore -h "$OLAP_HOST" -p "$OLAP_PORT" -U "$ETL_USER" -d "$BASE_TEST" --no-owner --exit-on-error "$FICHIER"

REQUETE="SELECT string_agg(t || '=' || n, ' ' ORDER BY t) FROM (
  SELECT 'dim_client' t, count(*) n FROM marts.dim_client UNION ALL
  SELECT 'dim_produit', count(*) FROM marts.dim_produit UNION ALL
  SELECT 'dim_categorie', count(*) FROM marts.dim_categorie UNION ALL
  SELECT 'fct_ventes', count(*) FROM marts.fct_ventes UNION ALL
  SELECT 'snap_clients', count(*) FROM snapshots.snap_clients) x"
SOURCE=$($PSQL -d "$OLAP_DB" -c "$REQUETE")
RESTAURE=$($PSQL -d "$BASE_TEST" -c "$REQUETE")
dropdb -h "$OLAP_HOST" -p "$OLAP_PORT" -U "$ETL_USER" "$BASE_TEST"

echo "Base OLAP    : $SOURCE"
echo "Restauration : $RESTAURE"
if [ "$SOURCE" = "$RESTAURE" ]; then
  echo "RESTAURATION OK"
else
  echo "ÉCART (normal seulement si la chaîne a tourné depuis la sauvegarde)"; exit 1
fi