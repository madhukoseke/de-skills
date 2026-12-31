# DIAGNOSE — failing, slow, expensive, or wrong-data systems

Use when something fails, runs slower than it should, costs more than expected, or produces data that can't be trusted. Pair this playbook with the knowledge file for the system involved; it holds the symptom tables.

## Contents

1. Classify the problem
2. Regression or chronic?
3. Reconstruct the failure chain
4. Work the hypotheses
5. Performance and cost loop
6. Ask for decisive evidence
7. Fix, validate, prevent
8. Report shapes

## 1. Classify the problem

| Class | First question | First evidence |
|---|---|---|
| Failing | Where did the *first* failure happen? | Error and stack trace of the first failed attempt, run history, upstream status |
| Slow | Where does the time go? | Stage, task, or operator timings; query profile; plan |
| Expensive | What is billed, and what drives it? | Bytes scanned, slot or credit consumption per query, cluster-hours, storage growth |
| Wrong data | Is it wrong at the source, in transit, or in transformation? | Row counts per hop, key uniqueness, null rates, min/max timestamps, sample diffs |

Classes overlap — a job can be slow because it spills, then fail when an executor dies. Work the one closest to the user's harm first.

## 2. Regression or chronic?

A sudden change means something changed. Before tuning anything, diff the last good run against the first bad one:

- **Inputs** — volume, file count and sizes, partitions, key distribution, schema, late or replayed data.
- **Code and dependencies** — deploys, library or runtime upgrades, query or model changes.
- **Plan** — join strategy, partition pruning, broadcast versus shuffle, statistics freshness.
- **Platform** — cluster or warehouse size, autoscaling, concurrency, quotas, preemption, version upgrades.
- **Neighbors** — source behavior, API rate limits, sink contention, locks, other workloads on shared capacity.

If input is roughly the same, the execution changed: compare plans and stage metrics. If input grew, the workload changed: check whether cost scales linearly or something superlinear (a fan-out join, a skewed key) appeared.

A chronic problem — always slow, always expensive — is a design question: measure where the time or money goes and attack the dominant cost.

## 3. Reconstruct the failure chain

Walk the path **Source → Ingestion → Transformation → Storage → Orchestration → Serving** and establish:

- **First failure** — the earliest point where behavior diverged. Everything after it is a symptom. A "table not found" in a downstream task caused by an upstream sensor timeout is an upstream problem.
- **Blast radius** — affected datasets, partitions, time ranges, consumers, dashboards, models, and SLAs.
- **Recovery** — what must be rerun, replayed, or corrected, and in what order (upstream first).
- **Replay safety** — for each step to rerun: is it idempotent? Would a rerun duplicate, drop, or overwrite? Fix that before rerunning (G003).

Stale or wrong dashboards are usually a symptom: an upstream run failed, was skipped, or "succeeded" with partial input, and nothing surfaced it.

### Wrong numbers in SQL, dbt and Airflow

1. Fix the comparison window, business timezone, currency, intended grain and source snapshot. Compare the same cohort across raw, staging, deduplication, enrichment and serving. Check an expected partition list against actual partitions. Two missing partitions can agree on both sides.
2. Separate the first observed discrepancy from its cause. Equal counts can hide substitutions or offsetting fan-out. Probe both directions with anti-joins, check key multiplicity and nulls, and reconcile exact amounts before changing a join. Raw agreeing with staging cannot rule out an incomplete export.
3. For dbt, run `scripts/dbt_evidence.py TARGET_DIR` on local artifacts. Follow failing test subjects to their models and consumers. Confirm against compiled SQL and the run's interval. A skipped consumer is at risk, not proof that it published bad data.
4. Compare Airflow's logical interval, attempts and upstream readiness with the artifact timestamps. Late dimensions may require preserving unknown members and refreshing enrichment once they arrive. Test both times and replay the same interval twice.
5. Generate bounded queries with `scripts/dq_sql.py reconcile --dialect duckdb --source stg_orders --target fct_orders --key order_id --group-by order_day --sum-columns amount --where "order_day = DATE '2026-10-01'"`. Supply trusted column names and predicates appropriate to the engine. Confirm both tables share the filter and database. Resolve key exceptions before trusting row differences. A limited sample cannot prove equivalence.

## 4. Work the hypotheses

Keep a short table and update it as evidence arrives:

| Hypothesis | Evidence for | Evidence against | Discriminating check | Status |
|---|---|---|---|---|

- Rank by likelihood times ease of checking. Prefer checks that split the space: "did input size change?" separates workload change from execution change.
- One discriminating check beats five plausible stories.
- Label each conclusion **Observed**, **Likely**, or **Possible**, and promote a hypothesis only on evidence.
- Name what would falsify the leading hypothesis.

## 5. Performance and cost loop

**Measure → locate the bottleneck → hypothesize → change one thing → benchmark → compare → document.**

- Measure the same way before and after: same input, same compute size, cache state stated.
- Locate the bottleneck from evidence — runtime per stage or operator; CPU versus I/O versus network versus waiting; spill; shuffle bytes; bytes scanned; slot or credit use; task-duration spread; file and partition counts; consumer lag.
- Change one variable per experiment so the effect is attributable and reversible (P014).
- Weigh both axes. Faster can cost more (bigger warehouse, more scanning), and cheaper can break an SLA. State both effects.
- Tune configuration after you understand the bottleneck. More executors or a bigger warehouse multiplies cost and usually leaves skew, spill, or a bad plan untouched.

## 6. Ask for decisive evidence

Request the artifact that would split your hypotheses, say how to get it, and say what it answers. The knowledge files list engine-specific details.

| System | Ask for | It answers |
|---|---|---|
| Spark | Summary metrics of the slowest stage (Spark UI → Stages); `df.explain("formatted")`; the first failed task's error and the executor log; the event log or History Server REST API | Skew, spill, shuffle volume, scan size, join strategy, memory failure type |
| Warehouse SQL | The query profile or plan with runtime statistics — `EXPLAIN ANALYZE` (PostgreSQL, Trino), BigQuery job execution details or `INFORMATION_SCHEMA.JOBS`, Snowflake Query Profile or `QUERY_HISTORY`, Databricks query profile | Bytes scanned, pruning, join explosion, spill, queueing |
| dbt | `target/run_results.json` (status, timing), compiled SQL under `target/`, the model's config | Which model regressed, what SQL actually ran, materialization and incremental logic |
| Orchestrator | The first failed attempt's task log, the run's task states and try numbers, scheduler logs for stuck or queued tasks | First failure, retries, upstream skips, sensor timeouts |
| Kafka and streaming | `kafka-consumer-groups --describe` (lag per partition), processing rate versus input rate, rebalance logs, checkpoint and watermark progress | Hot partition, slow handler, rebalance storm, stalled checkpoint |
| Data correctness | Row counts per hop, key uniqueness, null rates, min/max of event time, a sample of mismatched rows (`scripts/dq_sql.py` prints dialect-correct SQL) | Where the data first went wrong |
| Storage layout | A recursive listing of the table path (`scripts/file_layout_report.py`) | Small files, partition explosion, skewed partitions |
| Cost | Billing export or per-query cost views for the period before and after the change | Which workload, query, or resource drives the increase |

When the user can't get an artifact quickly, proceed on labeled assumptions and say what would change your mind.

## 7. Fix, validate, prevent

- **Fix** — the smallest change that removes the root cause, not the symptom. Workarounds are fine during an incident; name them as such and schedule the real fix.
- **Validate** — state the expected change in the metric that proved the diagnosis (task-time spread, spill, bytes scanned, lag, duplicate count), plus a correctness check that results are unchanged where they should be.
- **Prevent** — ask what made this possible: a missing alert, contract, test, idempotent write, or layout decision. Recommend at most three improvements, ordered by risk reduced per unit of effort.

## 8. Report shapes

**Before/after benchmark** — use measured numbers; mark estimates.

| Metric | Before | After | Source |
|---|---|---|---|
| Runtime | | | |
| Shuffle / bytes scanned | | | |
| Spill | | | |
| Cost per run | | | measured or estimated (state assumptions) |

The template lives in `assets/benchmark-report.md`.

**Incident-style summary** — when the diagnosis explains an outage or bad data, close with: Impact · Timeline · Root cause · Contributing factors · Resolution · Recovery · Preventive actions. For a full blameless write-up, switch to DOCUMENT and use `assets/postmortem-rca.md`.
