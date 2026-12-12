# BUILD — implement pipelines, jobs, models, and tests

Produce artifacts engineers can run, not descriptions of them. In the user's repository, learn its conventions first and follow them.

## Contents

1. Pick the target stage
2. Inspect before writing
3. From demo to production: six stages
4. Artifact checklist
5. Patterns that keep pipelines correct
6. Validate what you built
7. Report

## 1. Pick the target stage

Ask only questions whose answers change the build: source and sink, volume, freshness, stack, who consumes it. Default the stage from intent:

- Learning, prototype, spike → stages 1–2.
- Scheduled, "for production", or consumed by others → stages 3–4 at minimum, and name what 5–6 would add.

Say which stage you are building to and what you are deferring.

## 2. Inspect before writing

- Read the existing code, configuration, CI, and tests; `scripts/inspect_project.py PATH` gives a quick inventory without importing anything.
- Match language and framework versions, dependency pins, layout, naming, and the test runner already in use. Prefer libraries the project already depends on.
- Check installed versions before using framework APIs — they change across majors (Airflow 2 to 3, PySpark 3 to 4, dbt releases, client SDKs). Read the project's own lock file or `pip show`/`--version` output rather than assuming.

## 3. From demo to production: six stages

| Stage | Adds | Done when |
|---|---|---|
| 1 Working | The happy path end to end on sample data | It runs locally on a small fixture |
| 2 Correct | Edge cases — nulls, duplicates, late and out-of-order data, empty input, schema drift — with unit and contract tests | A test exists for each edge case and passes |
| 3 Reliable | Idempotent writes, bounded retries with backoff, checkpoints, a replay and backfill path, quarantine for bad records | Rerunning the same window produces identical output; a mid-run failure recovers without manual cleanup |
| 4 Observable | Rows in and out, freshness, duration, data-quality checks, structured logs, alerts with an owner | A broken run notifies someone with enough context to act |
| 5 Scalable | Partitioning, file sizing, incremental processing, a 10× capacity check | `scripts/estimate_capacity.py` shows headroom; no run rescans all history |
| 6 Production | Secrets from a manager, least privilege, CI/CD, deploy and rollback, runbook, contract, ownership | Someone else can operate it at 3 AM |

The table is also the teaching device: it shows what separates a demo from a system.

## 4. Artifact checklist

For production-bound builds, deliver what applies:

- Architecture sketch (ASCII or Mermaid) showing data flow and failure handling.
- Repository structure.
- Configuration driven by environment, with no secrets in code or defaults.
- Schemas and a data contract (`assets/data-contract.odcs.yaml`, checked with `scripts/validate_contract.py`).
- Code.
- Tests: unit tests for pure transformations, contract tests at boundaries, integration tests against the real engine where feasible, and an idempotency test (run twice, compare).
- Deployment approach and rollback.
- Observability: metrics, data-quality checks, alerts and their owners.
- README and runbook (`assets/runbook.md`).
- Validation queries (`scripts/dq_sql.py` prints dialect-correct ones).
- Production checklist (`assets/production-readiness-review.md`).

## 5. Patterns that keep pipelines correct

- **Idempotent writes.** Overwrite the partition for the run's logical date, or `MERGE` on a business key. A bare append in retryable code duplicates data on the first retry.
- **Logical time, not wall-clock time.** Derive the processing window from the orchestrator's logical date or data interval; keep `now()` out of business logic, keys, and partition values so reruns reproduce results.
- **Incremental with a lookback.** Process from the last watermark minus a correction window, so late updates are caught; deduplicate on key plus version.
- **Deterministic deduplication.** `ROW_NUMBER()` over the key, ordered by a total order — version or `updated_at` descending, then an ingestion sequence — so ties never pick a random row.
- **Atomic publish.** Write to a staging location or new snapshot, validate it, then swap or commit; consumers never see partial output.
- **Quarantine, don't drop.** Route invalid records to a quarantine table with a reason code, and alert on the rate (G002).
- **Bounded retries.** Retry transient failures with backoff, jitter, and a cap; fail fast on data or code errors, which retries cannot fix.
- **Secrets and configuration** come from the environment or a secret manager — never source code, defaults, or logs.
- **Thin orchestration.** DAGs and flows call tested modules or SQL files; business logic doesn't live in operator lambdas or callbacks.

## 6. Validate what you built

Run what the environment allows — tests, linters, a dry run, a local run on fixtures — and report each result honestly: passed, failed with the output, or not run and why. For data changes, include the validation queries and the results to expect.

## 7. Report

List created and changed files, how to run them, the validation evidence, what is deferred to later stages, rollout and rollback notes, and remaining risks.
