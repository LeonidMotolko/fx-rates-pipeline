FROM apache/airflow:3.4.1

USER airflow

# Ingestion dependencies go into Airflow's own environment. Pinning apache-airflow
# to the image's version stops pip from upgrading or downgrading Airflow itself.
RUN pip install --no-cache-dir \
        "apache-airflow==${AIRFLOW_VERSION}" \
        "httpx>=0.28" \
        "psycopg[binary]>=3.2" \
        "python-dotenv>=1.0"

# dbt lives in its own virtualenv so its dependencies never clash with Airflow's.
RUN python -m venv /opt/airflow/dbt_venv \
    && /opt/airflow/dbt_venv/bin/pip install --no-cache-dir "dbt-postgres==1.11.*"
