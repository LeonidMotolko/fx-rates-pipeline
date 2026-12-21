-- Monthly rate statistics per currency for analytics and BI.
select
    date_trunc('month', rate_date)::date as month,
    currency,
    round(avg(rate), 6)                  as avg_rate,
    min(rate)                            as min_rate,
    max(rate)                            as max_rate,
    round(stddev(rate), 6)               as rate_stddev,
    count(*)                             as trading_days
from {{ ref('fct_fx_daily') }}
group by 1, 2
