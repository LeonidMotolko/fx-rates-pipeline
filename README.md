# fx-rates-pipeline

[![CI](https://github.com/LeonidMotolko/fx-rates-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/LeonidMotolko/fx-rates-pipeline/actions/workflows/ci.yml)

Daily ECB exchange-rate ELT pipeline: **Python ingestion → PostgreSQL → dbt models with data-quality tests**, orchestrated by **Apache Airflow**, running in Docker and checked by GitHub Actions on every push.

## Architecture

```mermaid
flowchart LR
    subgraph AF["Airflow DAG fx_rates_pipeline · weekdays 18:00 Europe/Vilnius"]
    direction LR
    API["Frankfurter API<br/>(ECB reference rates)"] --> ING["Python loader<br/>httpx + Pydantic<br/>incremental upsert"]
    ING --> RAW[("PostgreSQL<br/>raw.fx_rates")]
    RAW --> STG["dbt staging<br/>stg_fx_rates (view)"]
    STG --> MARTS["dbt marts<br/>dim_currency<br/>fct_fx_daily (incremental)<br/>mart_fx_monthly"]
    MARTS --> TESTS{{"dbt data tests"}}
    end
```

| Layer | What it does |
| --- | --- |
| **Ingestion** (`src/fx_rates_pipeline/ingest`) | Fetches daily rates for a date range, validates the response with Pydantic, and upserts rows into `raw.fx_rates` |
| **Staging** (`dbt/fx/models/staging`) | Typed, normalised view over the raw table |
| **Marts** (`dbt/fx/models/marts`) | Currency dimension, daily fact with day-over-day change, monthly statistics |
| **Orchestration** (`airflow/dags/fx_pipeline.py`) | Airflow 3 DAG: `ingest → dbt_source_freshness → dbt_build`, weekdays at 18:00 Vilnius time (after the ECB publishes rates), 2 retries per task, no catchup |
| **Quality** | dbt tests, source freshness, a custom anomaly test, pytest unit and integration tests |
| **CI** (`.github/workflows/ci.yml`) | Lint, tests, a real load from the API and `dbt build` against a fresh PostgreSQL |

## Tech stack

Python 3.13 · uv · httpx · Pydantic · psycopg 3 · PostgreSQL 16 · dbt (Postgres adapter, dbt_utils) · Apache Airflow 3 · Docker Compose · pytest · ruff · pre-commit · GitHub Actions

## Quick start

Requirements: Docker, [uv](https://docs.astral.sh/uv/).

```bash
cp .env.example .env              # Windows: copy .env.example .env
uv sync
docker compose up -d              # PostgreSQL on localhost:5432

# Load history once, then run without --start to continue from the last loaded date
uv run python -m fx_rates_pipeline.ingest.load --start 2024-01-01

cd dbt/fx
uv run --env-file ../../.env dbt deps --profiles-dir .
uv run --env-file ../../.env dbt build --profiles-dir .
```

Run the tests from the repository root:

```bash
uv run pytest -v
```

The integration tests use the database from `.env` and are skipped when no `POSTGRES_*` variables are set.

### Run with Airflow

```bash
docker compose up -d --build      # PostgreSQL + Airflow (first build takes a few minutes)
docker compose logs airflow | grep -i password   # admin password for the UI
```

Open http://localhost:8080, log in as `admin`, unpause `fx_rates_pipeline` and trigger it. Airflow keeps its metadata in a separate `airflow` database on the same PostgreSQL; `docker/postgres-init` creates it when the volume is first initialised (on an existing volume run `docker compose exec postgres createdb -U admin airflow` once).

![Successful DAG run](docs/airflow-dag-run.png)

## Data model

| Model | Grain | Materialization | Notes |
| --- | --- | --- | --- |
| `raw.fx_rates` | date × base × currency | table (loader) | Primary key on `(rate_date, base, currency)` |
| `stg_fx_rates` | date × currency | view | Types and casing normalised, non-positive rates dropped |
| `dim_currency` | currency | table | First and last date each currency appears |
| `fct_fx_daily` | date × currency | incremental | Rate, previous working day's rate (`LAG`), change in % |
| `mart_fx_monthly` | month × currency | table | Average, min, max, standard deviation, trading days |

## Data quality

- **dbt tests:** `not_null`, `unique`, `relationships` (fact → dimension), `accepted_values` on the base currency, `dbt_utils.unique_combination_of_columns` on every model's grain.
- **Custom test:** `assert_no_extreme_daily_jumps` fails if a rate moves more than 20% in one working day.
- **Source freshness:** warns after 2 days and errors after 4 days without new data in `raw.fx_rates`.
- **pytest:** response parsing, retries on 5xx and network errors, no retries on 4xx, idempotent upsert against a real database.

## Design decisions

- **ELT, not ETL.** Raw rows land as delivered; all transformations live in SQL inside the database, where they are versioned, tested and easy to rebuild.
- **Idempotent, incremental loads.** The loader starts from the last loaded date and upserts on the primary key, so re-running it never creates duplicates and automatically catches up after missed days. The last day is reloaded on purpose to pick up ECB corrections.
- **Incremental fact with a lookback window.** `fct_fx_daily` reads a 10-day window so `LAG` always sees the previous working day, and rewrites only the last 3 days.
- **Exact numbers.** Rates are parsed as `Decimal` and stored as `numeric(18,6)`, never as floats.
- **Resilient API client.** Timeouts plus retries with growing pauses for network errors and 5xx responses; client errors (4xx) fail fast.
- **dbt in its own virtualenv inside the Airflow image.** dbt and Airflow pin overlapping libraries, so dbt gets a separate environment and the DAG calls it through `BashOperator`; the loader is imported directly as a Python `@task`.
- **No secrets in the repository.** Credentials come from `.env` (ignored by git); the dbt profile reads them through `env_var()`.

## Project structure

```
├── src/fx_rates_pipeline/ingest/   # API client, DB helpers, loader, raw schema SQL
├── airflow/                        # Dockerfile and the DAG
├── dbt/fx/                         # dbt project: sources, staging, marts, tests
├── tests/                          # pytest unit and integration tests
├── .github/workflows/ci.yml        # CI pipeline
├── docker/postgres-init/           # creates the Airflow metadata database
├── docker-compose.yml              # PostgreSQL + Airflow
└── .env.example                    # configuration template
```

## Roadmap

- [x] Airflow DAG to run the loader and `dbt build` every weekday, with retries
- [x] Freshness check as a scheduled task in the DAG
- [ ] Alert (email or Slack) when a DAG run fails
- [ ] Dashboard on top of `mart_fx_monthly` (Metabase)
