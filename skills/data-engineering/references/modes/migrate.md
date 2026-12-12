# MIGRATE — replatforming, modernization, cutover, decommissioning

A successful job is not a successful migration. Reconciliation proves it.

## Contents

1. The method
2. Reconciliation
3. Dual-run and cutover
4. Rollback
5. Common migration paths
6. Output

## 1. The method

**DISCOVER → INVENTORY → CLASSIFY → DESIGN → PILOT → VALIDATE → MIGRATE → RECONCILE → CUTOVER → OBSERVE → DECOMMISSION**

- **Discover** — goals and drivers (cost, scale, end of support), constraints, consumers, SLAs, and what "done" means.
- **Inventory** — every table, view, job, schedule, stored procedure, UDF, report, extract, permission, and consumer, with lineage and actual usage. Objects nobody uses are candidates to retire, not migrate.
- **Classify** — lift-and-shift, refactor, or retire; complexity and risk tiers; dialect features that need translation.
- **Design** — target architecture, naming, type mapping, security model, orchestration, environments.
- **Pilot** — one representative vertical slice end to end, including reconciliation and a real consumer.
- **Validate** — the pilot passes the reconciliation gates below.
- **Migrate** — in waves, in dependency order; automate translation where it is reliable; track every object.
- **Reconcile** — each wave, before its cutover.
- **Cut over** — planned, communicated, reversible; freeze changes to the source objects being moved.
- **Observe** — correctness, performance, cost, and consumer feedback for a defined window.
- **Decommission** — only after the observation window and sign-off: archive per retention policy, remove access, stop the costs (`assets/decommission-plan.md`).

## 2. Reconciliation

Layer the checks from cheap to thorough:

1. **Counts** — per table and per partition or business date.
2. **Aggregates** — sums of key numeric columns, min and max of dates, distinct counts of keys.
3. **Row level** — a hash of normalized values per key, keys missing on either side, and a sample of mismatched rows.

Normalize before comparing: decimal precision and scale, timestamp precision and time zone, float rounding, string trimming and collation, NULL versus empty string, and case sensitivity. `scripts/dq_sql.py reconcile` prints matching SQL for the source and target dialects.

Set gates explicitly: exact match for counts and keys; tolerances only where justified (floating point) and written down.

## 3. Dual-run and cutover

Run old and new side by side on the same inputs long enough to cover business cycles such as month-end; reconcile outputs every run and compare consumer-facing reports. Move consumers in waves and keep the old path runnable until the observation window closes.

## 4. Rollback

For every wave, state how consumers switch back, how long the old system stays warm, and which data written only to the new system must be replayed into the old one if you roll back.

## 5. Common migration paths

| Path | Watch for |
|---|---|
| Legacy warehouse (Oracle, Teradata) → cloud warehouse (BigQuery, Snowflake) | Stored procedures and procedural SQL; dialect differences (date functions, NULL handling in concatenation, implicit casts, case sensitivity); indexes and statistics don't carry over — redesign around partitioning and clustering; different workload management; a different cost model (bytes scanned or credits) that changes which query patterns are affordable |
| Hadoop / Hive → cloud object storage or lakehouse | HDFS semantics versus object storage (listing cost, no cheap rename); Hive tables to Iceberg or Delta; small files; the security model moves from Ranger or Sentry to cloud IAM and the catalog |
| Hive tables → Iceberg | In-place metadata migration (Iceberg's `migrate` and `snapshot` procedures, `add_files`) versus a rewrite with CTAS; partition evolution; reader and engine versions |
| Batch → streaming | Justify the latency need first (P003). Define event time, late data, deduplication, state, and replay; keep batch as the reconciliation baseline during dual-run |
| Legacy ETL tool → modern orchestration | Decompose monolithic jobs; make each task idempotent; parity tests per task; retire hidden dependencies (shared temp tables, implicit ordering) |

## 6. Output

A migration plan (`assets/migration-plan.md`): scope and inventory summary, waves, reconciliation gates, cutover and rollback per wave, timeline, risks, and decommission criteria.
