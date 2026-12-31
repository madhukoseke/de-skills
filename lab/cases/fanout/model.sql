select id, sum(o.amount) as gross, coalesce(sum(r.amount),0) as refunded
from orders o left join refunds r using (id) group by id
