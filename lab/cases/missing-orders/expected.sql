select order_id, amount,
       (select segment from customers c where c.customer_id = o.customer_id) as segment
from orders o
