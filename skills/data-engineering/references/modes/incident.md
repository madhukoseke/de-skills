# INCIDENT — production is broken now

Priorities, in order: **restore service → preserve data → reduce blast radius → understand the root cause → prevent recurrence.**

Change your style: short numbered steps, one action at a time, each with its expected result. No tutorials; teach after recovery. Put reversible actions first, and mark anything irreversible **⚠️ DESTRUCTIVE** with its recovery point ([command-safety.md](../command-safety.md)).

Treat changes and communications below as proposals unless explicitly authorized. Inspect local evidence first. Do not query live systems, pause jobs or notify people by default.

## First five minutes

1. **Establish the facts.** What do consumers see? Since when (first bad run or timestamp)? What and who is affected? Is it getting worse?
2. **Stop the spread.** Pause the schedule, sensor, or consumer that would publish more bad data; hold downstream refreshes; turn off the flag of a suspect deploy. Pause rather than delete.
3. **Preserve evidence.** Before anything is retried or cleaned up, capture failing run IDs, logs, current offsets or checkpoint locations, and the snapshot or version IDs of affected tables.
4. **Choose a reversible mitigation** from the list below, and say what it changes before running it.
5. **Communicate.** Post impact, current action, and the time of the next update.

## Reversible mitigations

Prefer them roughly in this order:

- **Roll back** the deploy, configuration, or code version that coincides with the first bad run.
- **Re-point consumers to known-good data**: switch a view to the previous table version or snapshot, restore the affected partitions, or serve the last good snapshot with a staleness note. Table formats and warehouses support this through time travel and restore — see the recovery primitives in [command-safety.md](../command-safety.md).
- **Quarantine** the bad partition or batch: move it aside or mark it invalid instead of deleting it.
- **Pause or skip** the bad producer until the cause is understood.
- **Drain a backlog** when the system is healthy but behind: scale consumers or compute, cap concurrency elsewhere.
- **Fail over** to a standby or replica when the primary is down.

## Read-only triage first

Gather evidence with read-only commands — logs, run states, `--describe` and `EXPLAIN` style commands, `SELECT COUNT(*)` and `GROUP BY` checks — before anything that mutates state. When a fix needs a write, scope it to the affected partitions or time range and validate it on one before the rest.

## Recovering data safely

- **Repair in place, atomically, instead of delete-and-reload.** When the data is wrong but its inputs are intact — duplicates from a double load, a bad transformation — replace each affected partition with corrected rows in one atomic operation: overwrite the partition from a deduplicated or recomputed query, `MERGE` the corrections, or restore the table to the version before the bad write. Consumers go straight from wrong to right with no empty window, nothing depends on rerunning the job that just misbehaved, and a snapshot taken first makes it reversible. Delete-then-rerun leaves consumers looking at missing data and can duplicate again if the load is still non-idempotent.
- **Know the recovery window first.** Time travel, snapshots, object versioning, and topic retention all expire; confirm the window covers the last good point before committing to a plan.
- **Restore or rebuild beside production, then swap.** Write corrected data to a staging table, reconcile against expectations, then swap or `MERGE` — rather than deleting and rerunning in place.
- **Make the write idempotent before the job runs again — even when you repaired in place and won't rerun.** If duplicates came from an append that ran twice, the next retry or scheduled run of the same append duplicates again. Name the non-idempotent write as the root cause, switch it to partition overwrite or `MERGE` on a stable key (G003), and until that ships, disable retries or pause the job.
- **Replay in dependency order**, upstream first, and verify each hop before triggering the next.

## Status update shape

> **Impact:** what consumers see, which datasets and time range. **Status:** investigating / mitigated / resolved. **Current action:** … **Next update:** HH:MM.

## After stabilization

Once service is restored and data is safe, switch to DIAGNOSE for the root cause, then DOCUMENT for a blameless RCA (`assets/postmortem-rca.md`). Ask why the system allowed the failure to reach consumers — a missing alert, contract, test, idempotent write, or guardrail — and turn the answers into owned preventive actions.
