# dbt project `fx`

Transforms the raw ECB rates in `raw.fx_rates` into analytics models.

| Layer | Model | Materialization | Purpose |
| --- | --- | --- | --- |
| staging | `stg_fx_rates` | view | Typed, normalised rates |
| marts | `dim_currency` | table | Currencies and the period each one covers |
| marts | `fct_fx_daily` | incremental | Daily rate with day-over-day change (`LAG`) |
| marts | `mart_fx_monthly` | table | Monthly average, min, max and volatility |

Data quality: `not_null`, `unique`, `relationships`, `accepted_values`,
`dbt_utils.unique_combination_of_columns`, source freshness on `raw.fx_rates`
and a custom test that fails on a daily move above 20%.

## Run

From this folder (`dbt/fx`), with Postgres running and `.env` filled in at the repo root:

```bash
uv run --env-file ../../.env dbt deps --profiles-dir .
uv run --env-file ../../.env dbt source freshness --profiles-dir .
uv run --env-file ../../.env dbt build --profiles-dir .
```

`dbt build` runs the models and their tests in dependency order.
