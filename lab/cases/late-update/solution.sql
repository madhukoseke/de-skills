select * from (select * from history union all select * from batch)
qualify row_number() over (partition by id order by version desc)=1
