with latest as (
  select id,name,seq,op='D' as is_deleted from changes
  qualify row_number() over (partition by id order by seq desc)=1
)
select l.* from latest l left join customers c on c.id=l.id and not c.is_deleted
where c.id is null or l.seq>=c.seq
union all
select c.* from customers c left join latest l using (id)
where l.id is null or (not c.is_deleted and l.seq<c.seq)
