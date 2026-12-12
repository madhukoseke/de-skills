# Backfill plan: {DATASET} {DATE_RANGE}

## Purpose and authority

- Reason: {Bug fix, late source, new column, incident recovery}
- Owner / approver: {NAMES}
- Exact scope: {Source, target, partitions, date range}
- Pinned versions: {Code, configuration, contract}

## Capacity and isolation

{Rows and bytes, required throughput, quotas, headroom left for daily production runs, concurrency cap, separate pool or warehouse. Use `scripts/estimate_capacity.py --backfill-days … --backfill-hours …`.}

## Execution

1. Record baseline counts and aggregates for the range, and the current published version.
2. Run one partition as a canary into a staging table.
3. Reconcile the canary; get approval to continue.
4. Process the rest in checkpointed batches with stop conditions.
5. Reconcile the full range; publish by swapping or replacing partitions atomically.

## Gates

| Gate | Pass condition | Evidence | Approver |
|---|---|---|---|
| Canary | {Counts and aggregates match expectations} | {Query output} | {Owner} |
| Full range | {Condition} | {Evidence} | {Owner} |

## Rollback and cleanup

{How to restore the previous version (snapshot, time travel, swap back), clean up partial output, retain checkpoints, and notify consumers.}
