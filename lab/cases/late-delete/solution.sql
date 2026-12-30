with candidates as (
  select id,name,seq,'U' as op from customers
  union all
  select id,name,seq,op from changes
), latest as (
  select * from candidates qualify row_number() over (partition by id order by seq desc)=1
)
select id,name,seq from latest where op <> 'D'
