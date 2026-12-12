-- Show missing, duplicated, extra and changed orders at the published grain.
with expected as (
    select order_id, amount from orders
), actual as (
    select order_id, amount from {{ ref('fct_orders') }}
)
(select * from expected except all select * from actual)
union all
(select * from actual except all select * from expected)
