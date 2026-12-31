select o.order_id, o.amount, c.segment
from orders o join customers c using (customer_id)
