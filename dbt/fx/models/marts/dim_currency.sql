-- One row per currency seen in the data, with its coverage period.
select
    currency,
    min(rate_date) as first_seen_date,
    max(rate_date) as last_seen_date,
    count(*)       as days_with_rate
from {{ ref('stg_fx_rates') }}
group by currency
