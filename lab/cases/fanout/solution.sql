select id, o.amount as gross, coalesce(r.refunded,0) as refunded
from orders o left join (select id, sum(amount) as refunded from refunds group by id) r using (id)
