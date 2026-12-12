select * from history union all select * from batch where version>(select max(version) from history)
