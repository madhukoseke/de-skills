# Data product SLO: {DATA_PRODUCT}

- Owner / on-call: {TEAM} · Consumers: {TEAMS} · Window: {28 days rolling} · Review: {Monthly}

| SLI | Good events | Valid events | Target | Measured at |
|---|---|---|---|---|
| Freshness | {Hours where the table is under 2 h behind} | {All hours} | {95%} | {Published table} |
| Completeness | {Partitions within the volume band} | {Expected partitions} | {99%} | {After publish} |
| Correctness | {Runs passing all blocking checks} | {All runs} | {99.5%} | {Before publish} |

## Error-budget policy

{What happens on fast burn, slow burn, and an exhausted budget: who is paged, which work pauses, which exceptions are allowed and who approves them.}

## Alert routing

| Condition | Urgency | Route | First action |
|---|---|---|---|
| {Fast burn} | Page | {Channel} | {Runbook section} |
| {Slow burn} | Ticket | {Queue} | {Runbook section} |

## Limitations and dependencies

{Excluded periods, measurement blind spots, upstream dependencies and their SLOs, planned improvements.}
