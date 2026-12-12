with latest as (select * from changes qualify row_number() over (partition by id order by seq desc)=1)
select id,name from latest where op <> 'D'
