select id,name,seq,is_deleted from (
  select * from customers
  union all
  select id,name,seq,op='D' from changes
)
qualify row_number() over (partition by id order by seq desc)=1
