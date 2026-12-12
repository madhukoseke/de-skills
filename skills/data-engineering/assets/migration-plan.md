# Migration plan: {CURRENT} → {TARGET}

- Owner: {NAME} · Approvers: {NAMES} · Target completion: {DATE}

## Outcomes and non-goals

{Why migrate (cost, scale, end of support), how success is measured, and what is deliberately out of scope.}

## Inventory summary

| Object type | Count | Used (last 90 days) | To migrate | To retire | Notes |
|---|---|---|---|---|---|
| Tables / views | | | | | |
| Jobs / schedules | | | | | |
| Stored procedures / UDFs | | | | | |
| Reports / extracts / consumers | | | | | |

## Method

DISCOVER → INVENTORY → CLASSIFY → DESIGN → PILOT → VALIDATE → MIGRATE → RECONCILE → CUTOVER → OBSERVE → DECOMMISSION

## Waves

| Wave | Scope | Dependencies | Pilot or production | Dates |
|---|---|---|---|---|
| 1 | {Representative vertical slice} | | Pilot | |

## Reconciliation gates

| Check | Method | Pass condition |
|---|---|---|
| Row counts | Per table and per business date | Exact |
| Aggregates | Sums of key measures; min/max dates; distinct keys | Exact (or documented tolerance for floats) |
| Row-level | Normalized row hashes per key; missing keys on either side | Zero unexplained differences |
| Consumer outputs | Key reports compared side by side | Signed off by consumer owners |

`scripts/dq_sql.py reconcile` prints the SQL for both dialects. Normalize types, time zones, and NULL versus empty strings before comparing.

## Cutover and rollback per wave

| Wave | Cutover steps | Rollback trigger | Rollback steps | Data written only to target that must be replayed back |
|---|---|---|---|---|
| | | | | |

## Observation window and decommission criteria

{How long both systems stay available, what is monitored, and the conditions to retire the source (`assets/decommission-plan.md`).}

## Risks and owners

{Top risks, mitigation, owner.}
