-- Test data: all hours FROM the split date (hidden from the model, used to score it)
select *
from {{ ref('ml_price_features') }}
where date_day >= '{{ var("ml_split_date") }}'