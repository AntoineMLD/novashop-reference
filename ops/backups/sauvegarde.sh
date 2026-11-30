#!/bin/sh
# Usage : sauvegarde.sh complete|partielle
#   complete  : pg_dump de toute la base OLAP          -> /backups/complete/olap_complete_<horodatage>.dump
#   partielle : pg_dump du seul schéma snapshots        -> /backups/partielle/olap_snapshots_<horodatage>.dump
# AUCUN mot de passe ici : pg_dump le lit dans ~/.pgpass.
# Chaque sauvegarde ajoute une ligne au journal etl_log.csv (pipeline = sauvegarde).
set -u
. /etc/sauvegarde.env
TYPE="${1:?Usage : sauvegarde.sh complete|partielle}"
HORODATAGE=$(date +%Y%m%dT%H%M%S)
case "$TYPE" in
  complete)  FICHIER="/backups/complete/olap_complete_${HORODATAGE}.dump";   OPTIONS="";              CIBLE="olap";           RETENTION=14 ;;
  partielle) FICHIER="/backups/partielle/olap_snapshots_${HORODATAGE}.dump"; OPTIONS="-n snapshots";  CIBLE="olap.snapshots"; RETENTION=3 ;;
  *) echo "Type inconnu : $TYPE"; exit 2 ;;
esac
mkdir -p "$(dirname "$FICHIER")"

DEBUT=$(date -Iseconds); T0=$(date +%s)
if ERREUR=$(pg_dump -h "$OLAP_HOST" -p "$OLAP_PORT" -U "$ETL_USER" -d "$OLAP_DB" -Fc $OPTIONS -f "$FICHIER" 2>&1) \
   && pg_restore --list "$FICHIER" > /dev/null 2>&1; then
  STATUT=ok
  MESSAGE="$(du -h "$FICHIER" | cut -f1) - $(pg_restore --list "$FICHIER" | grep -c 'TABLE DATA') tables"
  # Rotation : on garde $RETENTION jours
  find "$(dirname "$FICHIER")" -name '*.dump' -mtime +"$RETENTION" -delete
else
  STATUT=error
  MESSAGE=$(echo "$ERREUR" | tr '\n",' '   ' | cut -c1-400)
  rm -f "$FICHIER"
fi
FIN=$(date -Iseconds); DUREE=$(( $(date +%s) - T0 ))
# Fichiers rendus à l'utilisateur de la machine (Linux), sinon ils appartiennent à root
chown -R "${AIRFLOW_UID:-0}" /backups 2>/dev/null || true

# Journal (même format que common/logging_etl.py)
JOURNAL=/logs/etl_log.csv
if [ ! -s "$JOURNAL" ]; then
  echo "date_traitement,pipeline,etape,fichier_entree,cible,heure_debut,heure_fin,duree_s,lignes_traitees,lignes_rejetees,statut,message" > "$JOURNAL"
  chmod 666 "$JOURNAL"
fi
echo "$DEBUT,sauvegarde,$TYPE,,$CIBLE,$DEBUT,$FIN,$DUREE.000,0,0,$STATUT,\"$(basename "$FICHIER") $MESSAGE\"" >> "$JOURNAL"
echo "[$FIN] sauvegarde $TYPE : $STATUT - $FICHIER - $MESSAGE"

# Alerte Discord en cas d'échec
if [ "$STATUT" = error ] && [ -n "${DISCORD_WEBHOOK_URL:-}" ]; then
  curl -s -X POST -H 'Content-Type: application/json' -A 'NovaShop-alertes/1.0' \
       -d "{\"content\": \":rotating_light: **NovaShop** - échec du pipeline \`sauvegarde\` à l'étape \`$TYPE\` : $MESSAGE\"}" \
       "$DISCORD_WEBHOOK_URL" > /dev/null
fi
[ "$STATUT" = ok ]