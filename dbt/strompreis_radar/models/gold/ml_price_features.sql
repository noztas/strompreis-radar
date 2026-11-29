-- One row per hour: the target (price) + clues known 7 days before (option B)
select
    now.ts_utc,
    now.ts_berlin,
    now.date_day,

    -- target: what the model predicts
    now.price_eur_mwh,

    -- calendar clues: known in advance for every future day
    now.hour_of_day,
    d.weekday_number,
    d.is_weekend,
    d.is_holiday,
    d.month,

    -- lag clues: values from exactly 7 days earlier (already known)
    past.price_eur_mwh                                   as price_lag_7d,
    past.solar_mwh                                       as solar_lag_7d,
    past.wind_onshore_mwh + past.wind_offshore_mwh       as wind_lag_7d

from {{ ref('fct_market_hour') }} as now
left join {{ ref('fct_market_hour') }} as past
    on past.ts_utc = now.ts_utc - interval 7 days
left join {{ ref('dim_date') }} as d
    on d.date_day = now.date_day

where now.price_eur_mwh is not null      -- no target → nothing to learn
  and past.price_eur_mwh is not null     -- first week has no lag