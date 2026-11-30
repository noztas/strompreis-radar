-- Training data: all hours BEFORE the split date (the model learns from these)
select *
from {{ ref('ml_price_features') }}
where date_day < '{{ var("ml_split_date") }}'