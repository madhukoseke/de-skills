select o.order_id, o.amount, c.segment
from orders o left join customers c using (customer_id)
