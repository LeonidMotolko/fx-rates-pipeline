-- A rate should not move more than 20% in one working day; any row returned is a failure.
select rate_date, currency, prev_rate, rate, rate_change_pct
from {{ ref('fct_fx_daily') }}
where abs(rate_change_pct) > 20
