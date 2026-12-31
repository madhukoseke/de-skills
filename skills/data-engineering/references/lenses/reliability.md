# Lens: reliability and operability

Use when reviewing pipelines, jobs, DAGs, and designs for how they behave when things go wrong — and whether someone other than the author can run them.

## Replay and idempotency

- "If I rerun yesterday, what happens?" The answer should be: the same output, with no duplicates and no loss.
- Writes overwrite a partition, `MERGE` on a key, or commit transactionally. Appends are acceptable only when a deduplication key exists downstream.
- External side effects — API calls, emails, publishes — are idempotent or guarded by a key.
- Backfills can run for a range without colliding with live runs, with capped concurrency, ideally into staging and then swapped in.

## Retries and timeouts

- Retries are bounded, with exponential backoff and jitter; every network call has a timeout; non-retryable errors (bad data, code defects) fail fast.
- Orchestrator retries and in-task retries don't multiply into a storm, and the total retry time fits inside the SLA.

## Partial failure

- Publishing is atomic (staging plus swap, or a snapshot commit); consumers never see half-written output.
- Streaming checkpoints or offsets are committed after the sink write (at-least-once) or transactionally with it — never before.
- Poison records go to a quarantine or dead-letter path with a reason code, and that path is monitored.

## Dependencies

- Upstream delays are detected through freshness, not waited on forever: sensors and waits have timeouts, and late or partial upstream data does not publish downstream silently.
- Rate limits are respected, and credential rotation is handled without an outage.

## Observability — the eight questions

Did it run? Did it finish on time? Did it process the expected volume? Is the data correct? Is it fresh? Did the schema change? What did it cost? Where did the time go? Each should be answerable from emitted metrics and logs. Alerts must be actionable, owned, and routed — not a dashboard nobody watches.

## Recovery

- RPO and RTO are stated; restores have been tested; a runbook exists; deploys and data both have a rollback path.
- **The 3 AM test:** someone other than the author can diagnose and recover it with the runbook alone.

## Deployment

Environments differ by configuration, not code. Deploys are versioned and reversible. Schema migrations are backward compatible, so old and new code can run during the rollout.

## Report each finding as

Severity · location · failure scenario (what fails and how) · impact (loss, duplication, delay, who notices) · fix · how to test it (inject the failure) · confidence.
