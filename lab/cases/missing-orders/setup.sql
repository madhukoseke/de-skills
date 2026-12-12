create table orders as
select i as order_id, i as customer_id, (i * 0.01)::decimal(12,2) as amount
from range(1, 1001) r(i);
create table customers as
select i as customer_id, 'retail' as segment from range(1, 971) r(i);
