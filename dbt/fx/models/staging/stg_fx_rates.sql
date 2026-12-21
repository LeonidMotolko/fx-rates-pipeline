-- Clean, typed view over the raw rates: one row per date and currency.
select
    rate_date,
    upper(base)          as base_currency,
    upper(currency)      as currency,
    rate::numeric(18, 6) as rate,
    loaded_at
from {{ source('raw', 'fx_rates') }}
where rate > 0
