# Image Airflow de NovaShop : Airflow + dépendances de l'ETL + dbt dans un venv séparé
FROM apache/airflow:3.1.3-python3.12

COPY requirements.txt /tmp/requirements.txt
# On fige la version d'Airflow pour que pip ne la mette pas à jour par erreur
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" -r /tmp/requirements.txt

# dbt dans son propre environnement : évite les conflits de dépendances avec Airflow
RUN python -m venv /opt/airflow/dbt-venv \
 && /opt/airflow/dbt-venv/bin/pip install --no-cache-dir "dbt-core~=1.10.0" "dbt-postgres~=1.9.0"
ENV DBT_BIN=/opt/airflow/dbt-venv/bin/dbt