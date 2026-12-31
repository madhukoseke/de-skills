# Test plan: {PIPELINE_OR_CHANGE}

## Scope

{What is tested, what isn't, and why.}

## Test layers

| Layer | What it proves | Tool | Runs where |
|---|---|---|---|
| Unit | Transformation logic on small fixtures (nulls, duplicates, late data, boundaries) | {pytest, dbt unit tests} | CI |
| Contract | Inputs and outputs match their contracts | {Schema checks, dbt contracts, registry compatibility} | CI |
| Integration | Real engine behavior (SQL dialect, writes, permissions) | {Containers, dev workspace} | CI or pre-merge |
| Idempotency | Running the same window twice gives identical output | {Run-twice test with a diff} | CI |
| Data quality | Grain, uniqueness, freshness, reconciliation on real data | {dbt tests, checks} | Every production run |
| Recovery | Restore, replay, and backfill procedures work | {Drill} | Scheduled |

## Edge cases

| Case | Expected behavior | Test |
|---|---|---|
| Empty input | {No-op, no failure, no publish of empty partition} | |
| Duplicate records | {Deduplicated by key and version} | |
| Late or out-of-order records | {Picked up within the correction window} | |
| Schema addition | {Handled per contract policy} | |
| Upstream failure mid-run | {No partial publish} | |

## Exit criteria

{What must pass before merge and before release.}
