select id from audience where id not in (select id from blocked)
