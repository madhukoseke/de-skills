# Databricks SQL and Delta on Databricks

Last verified: 2026-10-07 — Databricks documentation (SQL warehouse types and creation, `system.query.history`, `system.billing.usage`, liquid clustering, predictive optimization). Spark job behavior is in [spark.md](../spark.md); Delta Lake mechanics are in [storage-table-formats.md](../storage-table-formats.md).

## Contents

1. Mental model
2. Evidence
3. Diagnosis by symptom
4. Design defaults
5. Review checklist

## 1. Mental model

- **SQL warehouses** run SQL on Databricks compute and bill DBUs (plus cloud instance costs for non-serverless types) while running. Types: **serverless**, **pro**, and **classic**. Photon runs on all three; predictive I/O on serverless and pro; intelligent workload management on serverless only.
- **Idle warehouses keep billing** until auto-stop fires: 45 minutes by default for pro and classic (minimum 10), 10 minutes by default for serverless (minimum 5 in the UI). The create form defaults to size X-Large — size from measurement, not the default.
- **Scaling**: warehouse size is per-query power (memory, parallelism); the cluster count range handles concurrency.
- **Tables** are usually Delta (or Iceberg) in Unity Catalog. Layout decides pruning: **liquid clustering** replaces partitioning and `ZORDER` (and can't be combined with them); `CLUSTER BY AUTO` lets Databricks choose keys from query patterns.
- **Predictive optimization** runs `OPTIMIZE`, `VACUUM`, and `ANALYZE` automatically on Unity Catalog managed tables, and is on by default for newer accounts — check before scheduling your own maintenance.

## 2. Evidence

| Ask for | It shows |
|---|---|
| Query profile (Databricks SQL UI) | Operator time, rows, spill, pruning, Photon coverage |
| `system.query.history` (records typically within an hour) — `total_duration_ms`, `waiting_for_compute_duration_ms`, `waiting_at_capacity_duration_ms`, `read_bytes`, `read_files_bytes`, `pruned_files_bytes`, `spilled_local_bytes`, `from_result_cache`, `produced_rows`, `written_bytes` | Slow or heavy statements, queueing, cache hits, pruning effectiveness. `statement_text` reads `<REDACTED>` unless you are an account admin or in the PII-access group |
| `system.billing.usage` (records typically within 12 hours) — `usage_quantity` in DBUs with usage metadata | Which warehouses, jobs, and workloads consume DBUs |
| `DESCRIBE DETAIL` / `DESCRIBE HISTORY` on tables | File counts, clustering, write and maintenance history |

```sql
-- Heaviest statements on one warehouse over the last week
SELECT statement_text, total_duration_ms / 1000 AS seconds, read_bytes / POW(1024, 3) AS gib_read,
       pruned_files_bytes / NULLIF(pruned_files_bytes + read_files_bytes, 0) AS pruned_share,
       spilled_local_bytes, waiting_at_capacity_duration_ms, from_result_cache
FROM system.query.history
WHERE compute.warehouse_id = '<warehouse-id>'
  AND start_time >= current_timestamp() - INTERVAL 7 DAYS
ORDER BY total_duration_ms DESC
LIMIT 20;
```

## 3. Diagnosis by symptom

### Symptom: DBU spend rose without more work

**Discriminating check.** `system.billing.usage` by warehouse and day, then that warehouse's statement mix and idle gaps in `system.query.history`.

**Causes.** Auto-stop longer than the gaps between queries (a 45-minute default kept warm by hourly or more frequent pollers); oversized warehouses; cluster ranges that scale out for bursty dashboards; heavy statements that lost pruning.

**Fixes.** Shorten auto-stop for interactive warehouses; move pollers and scheduled refreshes onto a small or serverless warehouse; right-size by measuring runtime at each size; restore pruning with liquid clustering on common filters; cache deterministic dashboard queries (result cache hits show in `from_result_cache`).

### Symptom: queries wait before running

**Signals.** `waiting_at_capacity_duration_ms` or `waiting_for_compute_duration_ms` large compared with execution time.

**Fixes.** Raise the maximum cluster count for concurrency, separate BI from ETL warehouses, or use serverless for faster start-up; scaling up the size helps single heavy queries, not queueing.

### Symptom: selective queries read most of the table

**Signals.** Low pruned share (`pruned_files_bytes` small relative to read); query profile shows full scans.

**Fixes.** Liquid clustering on the filter columns (or `CLUSTER BY AUTO`), then `OPTIMIZE` to cluster incrementally; filter directly on clustering columns; compact small files.

### Symptom: queries spill to disk

**Signals.** `spilled_local_bytes > 0`; slow sorts, joins, or aggregations in the profile.

**Fixes.** Fix fan-out joins and filter earlier first; then a larger warehouse size for that workload.

## 4. Design defaults

- Separate warehouses per workload class; serverless with short auto-stop for interactive and bursty use; size by measurement.
- Unity Catalog managed tables with predictive optimization, unless a documented reason requires manual maintenance.
- Liquid clustering instead of partitioning or `ZORDER` for new large tables; keep clustering keys to the columns queries actually filter on.
- Idempotent writes with `MERGE` or `INSERT OVERWRITE … REPLACE WHERE`-style partition replacement; Delta time travel and `RESTORE` as recovery points within retention.
- Tag warehouses and jobs so `system.billing.usage` attributes cost to owners.

## 5. Review checklist

- **P0** — `VACUUM` with retention below the recovery window; deleting table paths directly; appends in retried jobs.
- **P1** — partitioning combined with expectations of liquid clustering; joins that fan out; manual maintenance fighting predictive optimization.
- **P2** — warehouses left at default size and 45-minute auto-stop for light, sporadic workloads; one warehouse for every workload; no cost tags.
- **P3** — naming, comments, table properties left undocumented.
