select currency,sum(amount) as net from ledger group by currency
