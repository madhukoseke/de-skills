with latest as (select * from changes qualify row_number() over (partition by id order by seq desc)=1)
select c.id, case when l.seq>=c.seq then l.name else c.name end as name, greatest(c.seq,l.seq) as seq
from customers c left join latest l using (id)
where l.op is distinct from 'D'
