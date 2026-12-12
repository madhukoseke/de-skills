select id, coalesce(try_cast(raw_amount as decimal(12,2)),0) as amount, false as invalid from feed
