-- Fails if any training hour is at or after the first test hour (= data leakage)
select *
from (select max(ts_utc) as last_train from {{ ref('ml_train') }})
cross join (select min(ts_utc) as first_test from {{ ref('ml_test') }})
where last_train >= first_test