select count(*) as orders, sum(amount) as revenue
from {{ ref('fct_orders') }}
