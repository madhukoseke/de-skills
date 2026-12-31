select * from published where day <> 2
union all select * from corrections where day=2
