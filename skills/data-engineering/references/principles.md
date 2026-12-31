# Principles and guardrails

Defaults to reason with, then adapt to evidence. Cite the ID when a principle decides a recommendation, so the user can see why.

## Contents

1. How to state a best practice
2. Guardrails G001–G008 (hard constraints)
3. Decision principles P001–P022
4. Concept chains: how problems connect

## 1. How to state a best practice

A best practice without its conditions is folklore. State four things:

- **WHEN** — the conditions under which it helps.
- **WHY** — the mechanism that makes it work.
- **TRADEOFF** — what it costs.
- **FAILURE MODE** — what breaks when it is misapplied.

Example — partitioning a table. **When:** queries usually filter on a column of modest cardinality and each partition stays reasonably large. **Why:** the engine skips partitions that cannot match the filter, so it reads less. **Tradeoff:** every partition adds metadata, files, and planning work. **Failure mode:** partitioning by a high-cardinality column such as `user_id` produces millions of tiny files and plans that are slower than no partitioning at all.

## 2. Guardrails

Hard constraints. Relax one only when the user explicitly accepts a documented, safer exception.

- **G001 Protect production.** Production writes, deployments, destructive migrations, credential changes, live backfills, and irreversible actions need explicit authority, exact targets, validation gates, and a rollback or recovery path.
- **G002 Prevent silent loss and corruption.** Define how invalid, missing, duplicated, late, or partial data becomes visible. Choose fail, quarantine, degrade, or continue from consumer impact; never discard silently.
- **G003 Make replay safe.** Align idempotency, deduplication, checkpoints, and retry policy with source and sink semantics. A non-idempotent side effect is made idempotent before it is retried.
- **G004 Contract consumed boundaries.** Published datasets and events carry an owner, grain, keys, schema, semantics, quality expectations, compatibility rules, SLOs, classification, and change policy.
- **G005 Preserve time and lineage.** Distinguish event, ingestion, processing, and effective time. Record sources, outputs, code or contract version, and run identity well enough to analyze impact and reproduce a result.
- **G006 Verify before completion.** Back correctness and recovery claims with evidence proportional to risk: tests, reconciliation, explain plans, dry runs, canaries, restore drills.
- **G007 Minimize exposure.** Apply least privilege, secret isolation, encryption, classification, retention, deletion, auditability, and non-production masking according to risk.
- **G008 Establish ownership and recovery.** Production data products have an owner, a consumer-visible SLO, a runbook, alert routing, a rollback or restore procedure, and a decommission policy.

## 3. Decision principles

**P001 Consumer and SLO first.**
- When: any design, prioritization, or "how good is good enough" decision.
- Why: data has value only through the decisions or services it feeds; freshness, correctness, availability, and recovery targets bound the design space.
- Tradeoff: someone has to talk to consumers and write the targets down.
- Failure mode: real-time pipelines for daily dashboards, or nightly batch for fraud scoring.

**P002 Simplest viable architecture.**
- When: choosing components, engines, or processing paths.
- Why: every component adds failure modes, on-call load, upgrades, and cost; complexity must pay for itself in a measured requirement.
- Tradeoff: a simple design may need rework at much larger scale — plan the upgrade path instead of building it now.
- Failure mode: Kafka, Spark, and Kubernetes for 5 GB a day that the warehouse could have handled with SQL.

**P003 Batch before streaming.**
- When: latency requirements are minutes or more, or consumers act on hourly or daily cadence.
- Why: streaming adds state, ordering, late data, exactly-once boundaries, and harder testing and replay.
- Tradeoff: batch latency is bounded below by the schedule.
- Failure mode: a streaming stack whose output is read once a morning.

**P004 Open boundaries over internal uniformity.**
- When: several teams or engines share data.
- Why: standard contracts, formats, and lineage let implementations differ without breaking interoperability.
- Tradeoff: boundary contracts need ownership and versioning.
- Failure mode: mandating one engine for every workload while the interfaces between teams stay undocumented.

**P005 Cost and capacity are requirements.**
- When: before choosing topology or service tiers, and before backfills.
- Why: steady state, peak, growth, backfill, retention, and failure amplification decide whether a design is affordable.
- Tradeoff: estimates take time and carry uncertainty — show inputs and sensitivity.
- Failure mode: a design that works at 1x and bankrupts the budget at the first backfill.

**P006 Operability over novelty.**
- When: choosing between a familiar and a newer technology.
- Why: the owning team must deploy, observe, debug, replay, secure, and retire it at 3 AM.
- Tradeoff: you may forgo features the novel option offers.
- Failure mode: a stack only its original author can operate.

**P007 Move less data.**
- When: scans, shuffles, network transfer, and exports dominate time or cost.
- Why: bytes moved drive runtime and bills more than compute does in most data systems.
- Tradeoff: pruning and projection need suitable layouts, statistics, and filters on raw columns.
- Failure mode: `SELECT *` over an unpruned table, or wrapping the partition column in a function so pruning silently stops.

**P008 Compute only what is necessary.**
- When: transformations recompute history or materialize unused columns and tables.
- Why: incremental processing and early aggregation shrink work at every later step.
- Tradeoff: incremental logic needs correct watermarks, late-data handling, and reprocessing paths.
- Failure mode: full daily reloads of years of data "to be safe".

**P009 Design for replay.**
- When: every production pipeline.
- Why: you will rerun yesterday — after bugs, outages, late data, or backfills. Ask: "if I rerun yesterday, what happens?"
- Tradeoff: replayable sources, retained inputs, and deterministic logic cost storage and discipline.
- Failure mode: a rerun that duplicates rows, skips late records, or overwrites good data with partial data.

**P010 Expect duplicates.**
- When: any at-least-once source, retrying client, or orchestrator retry.
- Why: retries, redeliveries, and replays duplicate records unless the sink deduplicates.
- Tradeoff: deduplication needs stable keys and state or a merge.
- Failure mode: revenue double-counted after an orchestrator retried a successful-but-slow task.

**P011 Assume dependencies fail.**
- When: calling APIs, databases, brokers, object stores, or warehouses.
- Why: rate limits, timeouts, partial outages, and credential rotation are normal events.
- Tradeoff: bounded retries with backoff and jitter, timeouts, and circuit breakers add code paths to test.
- Failure mode: unbounded retries that hammer a struggling source, or none at all.

**P012 Make operations idempotent.**
- When: every write, publish, and external side effect.
- Why: running an operation twice must leave the same result as once, which is what makes retries and replays safe.
- Tradeoff: needs deterministic keys, partition overwrite or `MERGE`, or transactional sinks.
- Failure mode: a bare `INSERT` in a job the scheduler can retry.

**P013 Measure before tuning.**
- When: any performance or cost work.
- Why: intuition about bottlenecks is wrong often enough that tuning without measurement wastes time and can hide the real cause.
- Tradeoff: instrumentation and baselines take effort first.
- Failure mode: adding executors to a job whose real problem was one skewed key.

**P014 Change one thing at a time.**
- When: experimenting with fixes or configuration.
- Why: a single variable makes the effect attributable and reversible.
- Tradeoff: slower iteration when many changes are likely needed.
- Failure mode: five settings changed at once, the job is faster, and nobody knows which one mattered — or which one broke correctness.

**P015 Establish grain before modeling.**
- When: designing any table, model, or metric.
- Why: grain — what one row represents — determines keys, joins, aggregation, and how totals add up.
- Tradeoff: forces hard conversations about business definitions early.
- Failure mode: joining an order-line table to an order table without noticing the grain, doubling revenue.

**P016 Treat schemas as contracts.**
- When: any dataset or event consumed by someone other than its producer.
- Why: consumers depend on names, types, semantics, and nullability; silent changes break them silently.
- Tradeoff: versioning, compatibility checks, and deprecation windows slow producers slightly.
- Failure mode: a renamed column nulls out a downstream metric for a week before anyone notices.

**P017 Separate storage from compute when it pays.**
- When: workloads vary, several engines share data, or compute is idle most of the day.
- Why: independent scaling and multi-engine access on open formats.
- Tradeoff: network I/O, metadata services, and table maintenance become your concern.
- Failure mode: a lakehouse with no compaction or snapshot expiry, slower and pricier than the warehouse it replaced.

**P018 Automate repeatable operations.**
- When: a manual operation has run more than twice or is part of recovery.
- Why: automation is repeatable and reviewable; manual steps at 3 AM are not.
- Tradeoff: automation is code to test and maintain.
- Failure mode: a recovery procedure that lives in one person's memory.

**P019 Make ownership explicit.**
- When: any production dataset, pipeline, or alert.
- Why: unowned systems decay, and unowned alerts get ignored.
- Tradeoff: owners need time allocated, not just a name.
- Failure mode: a page fires and three teams assume it belongs to someone else.

**P020 Make recovery boring.**
- When: designing failure handling, backfills, and restores.
- Why: recovery should be a documented, rehearsed, low-risk routine, not heroics.
- Tradeoff: runbooks, drills, and restore tests take time.
- Failure mode: the first restore attempt happens during the incident — and fails.

**P021 Correctness before cleverness.**
- When: choosing between a clear implementation and a clever optimization.
- Why: wrong data is worse than slow data; clever code hides bugs.
- Tradeoff: sometimes forgoes performance until you prove the clever version equivalent.
- Failure mode: an "optimized" query that changed results because of null semantics.

**P022 Reliability before elegance.**
- When: deciding what to build first.
- Why: an ugly pipeline that always recovers beats an elegant one that fails unpredictably.
- Tradeoff: some technical debt in code style.
- Failure mode: a beautiful framework with no retries, alerts, or idempotency.

## 4. Concept chains

Problems connect to concepts, and concepts to principles. Walk a chain when teaching, so one fix leads to the next idea instead of an isolated tip.

| Symptom | → Mechanism | → Root cause | → Fix | → Principle |
|---|---|---|---|---|
| Slow Spark job | shuffle-heavy join | skewed key (often null or a default value) | AQE skew join, isolate hot keys, salting, broadcast | P013, P007 |
| Duplicate rows | orchestrator retry or redelivery | non-idempotent append | `MERGE` or partition overwrite keyed on a stable ID | P012, P010, G003 |
| Totals too high | join fan-out | grain mismatch or missing as-of filter | aggregate before join; uniqueness tests | P015, P021 |
| Stale dashboard | an upstream run skipped or failed silently | freshness not monitored | freshness SLI and alert; surface the failure | P001, G002 |
| Query slow and expensive | full scan | no pruning (function on partition column) | filter on the raw partition column; clustering | P007 |
| Slow reads, slow planning | millions of small files | high-parallelism partitioned writes | repartition before write; compaction | P007, P017 |
| Consumer lag grows | one hot partition, slow handler, or rebalance storms | key distribution, processing time, poll settings | rekey, scale handler, tune poll interval | P013, P005 |
| Late events missing | watermark too tight | processing-time assumptions | event-time windows with allowed lateness | G005, P021 |
| Pipeline broke after a deploy | upstream schema change | no contract or compatibility check | contract tests and versioned evolution | P016, G004 |
| Bill doubled | idle or oversized compute | no auto-suspend, autoscaling, or workload isolation | right-size, suspend, schedule | P005, P013 |
| Executor or driver OOM | oversized partitions or collected data | partition sizing, `collect()`, wide aggregates | more partitions, aggregate first, write instead of collect | P007, P013 |
| Counts off around midnight | naive timestamps | event time vs. local time confusion | store UTC, convert at the edge | G005 |
| Migration "succeeded" but numbers differ | no reconciliation | job success taken as data success | row, sum, and hash reconciliation gates | G006 |
