# Trino and Amazon Athena

Last verified: 2026-10-07 — Trino 483 documentation (SELECT, aggregate functions, general properties, fault-tolerant execution) and Amazon Athena documentation and pricing (per-query billing, service quotas, partition projection, workgroup data usage controls). Athena's SQL engine is Trino-based, so Trino behavior mostly applies; check Athena's engine version for exact function support.

## Contents

1. Mental model
2. Evidence
3. Diagnosis by symptom
4. Design defaults
5. Review checklist

## 1. Mental model

- Trino is a distributed SQL engine that queries data where it lives through **connectors** (Hive-style tables on object storage, Iceberg, Delta Lake, relational databases). It owns no storage: performance depends on file formats, file sizes, partitioning, and statistics in the underlying tables.
- **Joins** are *broadcast* (copy the smaller side to every worker) or *partitioned* (hash both sides). `join_distribution_type` defaults to `AUTOMATIC`, choosing from statistics — missing statistics lead to poor choices.
- **Memory is bounded per query**; queries that exceed limits fail unless spilling is configured. **Fault-tolerant execution** is off by default; `retry-policy=QUERY` or `TASK` enables retries (`TASK` needs an exchange manager for intermediate data).
- **Athena** runs Trino-based SQL serverlessly over the Glue Data Catalog. On-demand pricing bills **bytes scanned per query, rounded up to the nearest MB, with a 10 MB minimum per query**; DDL and failed queries are not charged, and canceled queries are billed for the data scanned. Provisioned capacity is the alternative billing model.

## 2. Evidence

| Ask for | It shows |
|---|---|
| `EXPLAIN ANALYZE <query>` (Trino) | Per-operator rows, CPU, wall time, and input bytes; join distribution; whether dynamic filtering applied |
| Trino Web UI query details | Stage and task skew, memory, spilled data, failures |
| Athena query details or `GetQueryExecution` statistics | Data scanned, engine execution time, queueing time |
| Table layout: partition count, files per partition, formats | Whether pruning and file sizes help or hurt |

## 3. Diagnosis by symptom

### Symptom: an Athena bill or query scans far more data than expected

**Causes.** Uncompressed row formats (CSV, JSON); no partitioning, or filters that don't use the partition columns; `SELECT *`; many tiny files; querying raw data repeatedly instead of a curated table.

**Fixes.** Convert to Parquet or ORC with compression (CTAS or a transformation job); partition by the common filter and filter on it directly; select needed columns; compact small files; use workgroup data usage controls — a per-query limit cancels any query that scans past it.

### Symptom: queries spend their time planning or listing partitions

**Cause.** Tables with very many partitions resolved through catalog metadata lookups.

**Fixes.** Athena partition projection computes partition values and locations from table properties instead of querying the Glue Data Catalog; or move to Iceberg tables, which track files in metadata.

### Symptom: a join is slow or runs out of memory

**Causes.** A broadcast of a side that is actually large (missing or stale statistics); a skewed join key; join explosion.

**Fixes.** Collect statistics (`ANALYZE` on the connector, where supported); set `join_distribution_type` to `PARTITIONED` for large-to-large joins; check key uniqueness and skew; pre-aggregate before joining.

### Symptom: long queries fail when a worker is lost

**Fix.** Enable fault-tolerant execution (`retry-policy=TASK` with an exchange manager for long batch queries, `QUERY` for short ones) on clusters that run long ETL; check that the connectors in use support it.

### Symptom: a `NOT IN`, `QUALIFY`, or dialect query fails or returns nothing

**Notes.** Trino has no `QUALIFY` — wrap window functions in a subquery. `NOT IN` with NULLs returns no rows, as everywhere ([sql.md](../sql.md)). Use `try()` or `try_cast()` to turn errors into NULLs deliberately, and `count_if()` or `FILTER (WHERE …)` for conditional aggregates.

## 4. Design defaults

- Columnar formats with compression; files in the hundreds of megabytes; coarse partitions on common filters.
- Iceberg tables for data that changes or is queried by several engines; Athena supports Iceberg DML and maintenance.
- Workgroups per team or workload with data usage controls and query result locations.
- Statistics collected on large tables used in joins.
- CTAS or scheduled transformations to materialize curated tables rather than repeatedly scanning raw data.

## 5. Review checklist

- **P0** — `DROP` or overwrite of external table locations without a copy; deleting object-store paths outside the table format.
- **P1** — joins without uniqueness checks; filters that bypass partition columns on large tables; `NOT IN` over nullable columns.
- **P2** — CSV or JSON as the analytic serving format; no workgroup limits; thousands of tiny files; no statistics on large join tables.
- **P3** — naming, view organization.
