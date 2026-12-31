select 1 as id, null::varchar as name, 3 as seq, true as is_deleted
union all
select 2, if(late,'Bea','Ben'), if(late,5,4), false
from (select count(*)>0 as late from changes where id=2)
