select id,name from changes where op <> 'D'
qualify row_number() over (partition by id order by seq desc)=1
