# Amazon Redshift

Last verified: 2026-10-07 — Amazon Redshift Database Developer Guide (SVV_TABLE_INFO, SYS_QUERY_HISTORY, data redistribution in query plans, distribution styles, QUALIFY, unsupported PostgreSQL features). Pair with [sql.md](../sql.md); Redshift SQL resembles PostgreSQL but differs in important places.

## Contents

1. Mental model
2. Evidence
3. Diagnosis by symptom
4. Design defaults
5. Review checklist

## 1. Mental model

- A cluster (provisioned RA3 nodes with managed storage) or a Serverless workgroup splits each table across **slices**. Queries run in parallel on slices, so **how rows are distributed** decides how much data moves during joins and aggregations.
- **Distribution styles:** `KEY(column)` co-locates rows with the same key; `ALL` copies a small table to every node; `EVEN` spreads rows round-robin; `AUTO` lets Redshift choose and change the style as the table grows.
- **Sort keys** order data on disk, so zone maps let scans skip blocks for range filters on the sort key. Rows loaded out of order stay unsorted until vacuumed.
- **Statistics** drive the planner; stale statistics produce bad join orders and needless redistribution.
- **Workload management** (WLM) queues queries by class and sets their memory and concurrency; queueing shows up as queue time, not execution time.
- Not PostgreSQL: several PostgreSQL features are documented as unsupported — for example `IS DISTINCT FROM` — and integer division truncates.

## 2. Evidence

| Ask for | It shows |
|---|---|
| `EXPLAIN` of the query | Join order, and the redistribution label on each join step |
| `SYS_QUERY_HISTORY` — `elapsed_time`, `queue_time`, `execution_time` (all microseconds), `status`, `result_cache_hit`, `error_message` | Queueing versus execution; failures; cache hits |
| `SYS_QUERY_DETAIL` for a query | Per-step time, rows, and bytes |
| `SVV_TABLE_INFO` — `diststyle`, `skew_rows`, `unsorted`, `stats_off`, `tbl_rows` | Distribution skew, unsorted share, stale statistics |

**Redistribution labels in `EXPLAIN`.** `DS_DIST_NONE` and `DS_DIST_ALL_NONE` mean no data moved — good. `DS_DIST_INNER` or `DS_DIST_OUTER` redistribute one side; `DS_BCAST_INNER` broadcasts the whole inner table to every node; `DS_DIST_ALL_INNER` sends the inner table to a single slice; `DS_DIST_BOTH` redistributes both sides — expensive on large tables.

```sql
-- Tables most likely to hurt: skewed distribution, unsorted rows, stale statistics
SELECT "schema", "table", diststyle, skew_rows, unsorted, stats_off, tbl_rows
FROM svv_table_info
ORDER BY GREATEST(COALESCE(skew_rows, 0), COALESCE(unsorted, 0), COALESCE(stats_off, 0)) DESC
LIMIT 20;
```

## 3. Diagnosis by symptom

### Symptom: a join on two large tables is slow

**Signals.** `DS_DIST_BOTH` or `DS_BCAST_INNER` on a large table in `EXPLAIN`; high step time in `SYS_QUERY_DETAIL`.

**Fixes.** Distribute both large tables on the join key (`KEY`) when that join dominates the workload; use `ALL` for small, slowly changing dimensions; check that the distribution key doesn't create skew (next symptom); refresh statistics with `ANALYZE`.

### Symptom: one slice does most of the work

**Signals.** `skew_rows` well above 1 in `SVV_TABLE_INFO`; one slice's step time dominates.

**Cause.** A `KEY` distribution on a column with a dominant value — often NULL or a default.

**Fix.** Choose a higher-cardinality, evenly distributed key, or `EVEN`/`AUTO`, and handle the hot value separately in queries.

### Symptom: range scans read far more blocks than expected

**Signals.** High `unsorted` percentage; filters on the sort key still scan widely.

**Fixes.** Load in sort-key order where possible; let automatic vacuum sort, or run `VACUUM SORT ONLY` off-peak on large tables; choose a sort key that matches the most common range filter (often the event date).

### Symptom: plans got worse after large loads

**Signals.** High `stats_off`; join order or redistribution changed.

**Fix.** `ANALYZE` the affected tables (automatic analyze runs in the background but can lag big loads); then compare the plan.

### Symptom: queries wait before running

**Signals.** `queue_time` dominates `elapsed_time` in `SYS_QUERY_HISTORY`.

**Fixes.** Review WLM queues and priorities; separate ETL from BI workloads; use automatic WLM; consider concurrency scaling for read bursts; reschedule heavy batch away from interactive peaks.

### Symptom: duplicates after a retried load

**Fixes.** Load into a staging table with `COPY`, deduplicate, then `MERGE` into the target, or delete the batch's range and insert it inside one transaction so readers never see a gap.

## 4. Design defaults

- Start with `AUTO` distribution and sort keys unless measurement says otherwise; distribute large fact tables on their dominant join key only when its values are evenly spread; `ALL` for small dimensions.
- Sort keys on the column most queries filter by range (usually a date).
- Load with `COPY` from many similarly sized files in object storage rather than row-by-row inserts.
- Separate workloads with WLM queues; watch queue time as an SLI.
- Remember the PostgreSQL differences: use `COALESCE` or `CASE` instead of `IS DISTINCT FROM`; `QUALIFY` is supported; integer division truncates.

## 5. Review checklist

- **P0** — `DELETE` or `TRUNCATE` on production tables without a snapshot or a scoped predicate; appends in retried loads.
- **P1** — `KEY` distribution on skewed columns; joins that redistribute both large sides every run; relying on `IS DISTINCT FROM`.
- **P2** — row-by-row inserts instead of `COPY`; stale statistics after large loads; no workload separation.
- **P3** — naming, encoding choices left to defaults without review on very large tables.
