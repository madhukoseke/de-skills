# Runbook: {PIPELINE_OR_DATA_PRODUCT}

## What this system is

{One paragraph: purpose, consumers, and what breaks for them when it fails.}

- Owner and on-call: {TEAM, ROTATION, ESCALATION}
- SLOs: {Freshness, completeness, correctness targets — link}
- Contract, catalog, lineage: {LINKS}
- Code and deploy version lookup: {HOW}

## Dependencies

| Dependency | Type (source, sink, service) | Failure symptom here | Owner |
|---|---|---|---|
| {Source DB} | Source | {Freshness alert, extract failures} | {Team} |

## Metrics that matter

| Metric | Normal range | Where to see it |
|---|---|---|
| {Rows loaded per run} | {Band} | {Dashboard} |

## Alerts

### {ALERT_NAME}

- **Means:** {What condition fired and the consumer impact}
- **Likely causes:** {Ranked list}
- **First checks (read-only):** {Commands, queries, dashboards}
- **Safe mitigations:** {Reversible actions first; mark anything destructive ⚠️ with its recovery point}
- **Escalate when:** {Condition and to whom}

## Diagnose

1. Confirm consumer impact and the affected time range.
2. Find the first failure in the run history and its log.
3. Check dependencies and recent changes (deploys, schema, configuration).

## Recover

{How to rerun safely — the job is idempotent for its window — and in which order.}

## Replay and backfill

{Command or workflow, concurrency limits, staging and swap steps, reconciliation to run afterwards (`assets/backfill-plan.md` for large ranges).}

## Roll back

{Code rollback, data rollback (snapshot, time travel, partition restore), and how to verify.}

## Escalation

{When to page whom; when to declare an incident.}
