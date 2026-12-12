select currency,sum(amount::double) as net from ledger group by currency
