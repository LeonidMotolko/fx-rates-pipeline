"""Weekday ELT run: load ECB rates, check source freshness, then build dbt models and tests."""

from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task

DBT = "/opt/airflow/dbt_venv/bin/dbt"
DBT_DIR = "/opt/airflow/project/dbt/fx"
DBT_ARGS = f"--project-dir {DBT_DIR} --profiles-dir {DBT_DIR}"


@dag(
    dag_id="fx_rates_pipeline",
    description="ECB rates: Python ingestion -> PostgreSQL -> dbt",
    # ECB publishes reference rates around 16:00 CET, so run after that on working days.
    schedule="0 18 * * 1-5",
    start_date=pendulum.datetime(2026, 12, 1, tz="Europe/Vilnius"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["fx", "elt", "dbt"],
)
def fx_rates_pipeline():
    @task
    def ingest() -> int:
        """Load from the last loaded date up to today; safe to re-run (upsert)."""
        from fx_rates_pipeline.ingest.load import run

        return run()

    source_freshness = BashOperator(
        task_id="dbt_source_freshness",
        bash_command=f"{DBT} source freshness {DBT_ARGS}",
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"{DBT} deps {DBT_ARGS} && {DBT} build {DBT_ARGS}",
    )

    ingest() >> source_freshness >> dbt_build


fx_rates_pipeline()
