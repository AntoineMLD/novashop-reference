#!/bin/sh
# Installe le .pgpass (fourni comme secret Docker) avec les droits 600 exigés par libpq,
# exporte l'environnement pour cron (cron ne transmet pas les variables), puis lance crond.
set -eu
cp /run/secrets/pgpass /root/.pgpass
chmod 600 /root/.pgpass
env | grep -E '^(OLAP_|ETL_USER|TZ|DISCORD_WEBHOOK_URL|AIRFLOW_UID)=' | sed 's/^/export /' > /etc/sauvegarde.env
mkdir -p /backups/complete /backups/partielle
echo "Sauvegardes planifiées :"; grep -v '^#' /etc/crontabs/root
exec crond -f -l 6