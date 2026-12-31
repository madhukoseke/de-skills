select id from audience a where id is not null
and not exists (select 1 from blocked b where b.id=a.id)
