select * from ledger anti join incoming using(payment_id)
union all select * from incoming
