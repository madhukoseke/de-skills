select e.day,count(d.day) as rows_seen from expected_days e left join deliveries d on e.day=d.day group by e.day
