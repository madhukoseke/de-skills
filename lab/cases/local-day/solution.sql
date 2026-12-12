select id, cast(ts at time zone 'America/Los_Angeles' as date) as day from events
