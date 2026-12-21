{{ config(
    materialized='incremental',
    unique_key=['rate_date', 'currency'],
    incremental_strategy='delete+insert'
) }}

-- Daily rate per currency with the change versus the previous working day.
-- Incremental runs read a 10-day window so LAG always sees the previous day,
-- and rewrite the last 3 days to pick up late ECB corrections.

with source as (
    select rate_date, currency, rate
    from {{ ref('stg_fx_rates') }}
    {% if is_incremental() %}
    where rate_date >= (select max(rate_date) - interval '10 days' from {{ this }})
    {% endif %}
),

with_prev as (
    select
        rate_date,
        currency,
        rate,
        lag(rate) over (partition by currency order by rate_date) as prev_rate
    from source
)

select
    rate_date,
    currency,
    rate,
    prev_rate,
    rate - prev_rate                                          as rate_change,
    round((rate - prev_rate) / nullif(prev_rate, 0) * 100, 4) as rate_change_pct
from with_prev
{% if is_incremental() %}
where rate_date >= (select max(rate_date) - interval '3 days' from {{ this }})
{% endif %}
