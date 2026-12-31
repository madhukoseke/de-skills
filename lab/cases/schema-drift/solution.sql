with parsed as (select *, try_cast(raw_amount as decimal(12,2)) as amount from feed)
select id, amount, raw_amount is not null and amount is null as invalid from parsed
