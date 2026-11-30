#!/bin/bash
# Lancé une seule fois par l'image postgres, à la création du volume.
# Passe les mots de passe du .env à roles.sql sous forme de variables psql.
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
     -v base="$POSTGRES_DB" \
     -v etl_pw="$ETL_PASSWORD" \
     -v melody_pw="$MELODY_PASSWORD" \
     -v antoine_pw="$ANTOINE_PASSWORD" \
     -v elie_pw="$ELIE_PASSWORD" \
     -v analyst_pw="$ANALYST_PASSWORD" \
     -f /novashop/infra/sql/roles.sql