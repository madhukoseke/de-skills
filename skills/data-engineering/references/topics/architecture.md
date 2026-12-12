# Architecture — requirements, reference designs, and how they evolve

Last verified: 2026-10-07 — architecture guidance here is engine-neutral; product facts it relies on are verified in the `tech/` files it links. Method for running a design conversation lives in [modes/design.md](../modes/design.md).

## Contents

1. Start from requirements
2. Reference architectures
3. Decisions that come up every time
4. Layering conventions
5. Evolution: MVP → Production → Scale
6. Failure modes of architectures
7. Review checklist

## 1. Start from requirements

Write these down before naming a technology (P001, P005):

| Requirement | Questions | Why it changes the design |
|---|---|---|
| Consumers and decisions | Who reads it, how, and what does stale or wrong data cost them? | Sets the SLO and how much reliability machinery is justified |
| Freshness / latency | Seconds, minutes, hours, daily? Which consumers need which? | Decides batch versus streaming, and where |
| Volume and growth | Rows and bytes per day, peak-to-average, growth rate | Sizes storage, compute, partitions; reveals the first bottleneck |
| Source behavior | Mutable or append-only? Deletes? Change capture available? Rate limits? | Decides full, incremental, or CDC ingestion |
| Access patterns | Filters, joins, aggregations, point lookups, concurrency | Decides modeling, layout, and serving store |
| Correctness | Exactness, deduplication, ordering, late data tolerance | Decides idempotency, state, and reconciliation |
| Recovery | RPO, RTO, replay horizon | Decides retention, snapshots, and backfill paths |
| Security and compliance | Classification, residency, deletion obligations | Decides regions, masking, retention, lineage |
| Team and platform | Skills, on-call capacity, existing stack and cloud | Decides what the team can actually operate |

Run `scripts/estimate_capacity.py` with the volume and constraints to see what breaks first as volume grows.

## 2. Reference architectures

Use these as starting points, chosen by requirements.

**Warehouse-centric ELT** — managed connectors or CDC land raw data in the warehouse; SQL models (dbt) build curated layers; BI and reverse ETL read marts.
- *Best when:* most consumers are analytical, data fits the warehouse's cost model, the team is SQL-first.
- *Avoid when:* heavy non-SQL processing, multi-engine access to the same data, or very large raw volumes that are cheaper in object storage.

**Lakehouse** — object storage with an open table format (Iceberg, Delta, Hudi) and a catalog; Spark, SQL engines, and ML tools share the same tables.
- *Best when:* several engines need the same data, raw volumes are large, ML and SQL share data, or vendor independence matters.
- *Avoid when:* a small team without capacity for table maintenance and catalog operations; a single warehouse already serves every consumer.

**Streaming pipeline** — events into a broker; a stream processor maintains state and writes to a serving store or warehouse; batch reconciliation corrects the stream.
- *Best when:* a decision loses value within minutes (fraud, operations, personalization).
- *Avoid when:* consumers read hourly or daily — batch meets the SLO at a fraction of the cost and complexity (P003).

**Hot path plus batch correction** — a streaming path for low latency and a batch path that recomputes authoritative results from the same raw events. Prefer one codebase or engine for both paths where possible; two independently written implementations of the same logic drift.

**Operational analytics and reverse ETL** — curated warehouse data pushed back into operational tools. Treat each sync as a consumer with a contract, idempotent upserts, and rate limits.

## 3. Decisions that come up every time

| Decision | Choose A when | Choose B when |
|---|---|---|
| Batch vs streaming | Latency target of minutes or more; simpler operations | Value decays within minutes; the team can operate state, ordering, and replay |
| Warehouse vs lakehouse | One primary engine; integrated governance; SQL-first team | Multiple engines; large raw volumes; open formats required |
| Managed connectors vs custom ingestion | Standard SaaS and database sources; small team | Unsupported sources, extreme volume, or strict control over extraction |
| Full reload vs incremental vs CDC | Small or self-correcting tables | Large mutable sources; deletes matter; freshness matters |
| One shared platform vs team-owned stacks | Common needs; platform team exists | Strong domain autonomy, with shared contracts and standards |

State why the recommendation fits, why not the alternative, and the trigger that would reverse it.

## 4. Layering conventions

- **Raw / staged / curated** (or bronze / silver / gold): raw is immutable or replayable; staged is cleaned, typed, and deduplicated; curated is modeled for consumers with contracts. Layers earn their place when they change grain, ownership, quality guarantees, or access — not because the convention lists three.
- **Data mesh** is an organizational choice: domains own data products with contracts and SLOs on shared platform capabilities. It fits large organizations with strong domain teams; small teams adopting it pay coordination costs for autonomy they don't need.

## 5. Evolution: MVP → Production → Scale

- **MVP** — the fastest correct design: often scheduled SQL in the existing warehouse, with idempotent loads and basic tests.
- **Production** — the same design made reliable: contracts, data-quality checks, observability, alerts with owners, runbooks, backfill paths, access controls.
- **Scale** — change components only when a measured trigger fires: freshness requirements tighten below what batch can deliver; scans or slots exceed budget; concurrency causes queueing; a second engine needs the data.

Name the trigger for each future step; don't build it today (P002).

## 6. Failure modes of architectures

- Streaming for consumers that read daily; three engines where one would do.
- Two implementations of the same business logic that drift apart.
- No replay path: raw data discarded after transformation, so bugs can't be fixed retroactively.
- Platform choices the team can't operate (P006).
- Shared tables without contracts or owners, so every change risks a silent break.
- Costs that scale with history (full reloads, unpruned scans) rather than with change.

## 7. Review checklist

- **P0** — no recovery path for data the business depends on; designs that lose or duplicate data under ordinary failures.
- **P1** — requirements (SLO, volume, recovery) absent or contradicted by the design; components with no requirement behind them; no reconciliation between parallel paths.
- **P2** — no capacity estimate; no named triggers for scaling steps; ownership unclear.
- **P3** — naming, diagram clarity.
