# Snowflake

Last verified: 2026-10-07 — Snowflake documentation (virtual warehouses and billing, CREATE WAREHOUSE, multi-cluster warehouses, persisted query results, ACCOUNT_USAGE.QUERY_HISTORY, compute cost, Time Travel). Pair with [sql.md](../sql.md).

## Contents

1. Mental model
2. Evidence
3. Diagnosis by symptom
4. Design defaults
5. Recovery primitives
6. Review checklist

## 1. Mental model

- **Virtual warehouses** are compute clusters billed in credits while running: per-second billing with a **60-second minimum every time a warehouse starts or resumes**. Each size up doubles the credits per hour (X-Small 1, Small 2, Medium 4, Large 8, X-Large 16, …). A bigger warehouse costs proportionally more per hour; it saves money only if queries finish proportionally faster.
- **Idle time is billed.** A warehouse runs until `AUTO_SUSPEND` seconds of inactivity pass (600 by default; the suspend check runs about every 30 seconds; 0 or NULL means it never suspends). A dashboard querying every five minutes keeps a warehouse with a ten-minute auto-suspend running all day.
- **Cloud services** (compilation, metadata, security) are charged only for the part of a day's usage that exceeds 10% of that day's warehouse usage.
- **Storage** is micro-partitions with per-column min/max metadata. Pruning skips micro-partitions whose ranges can't match the filter; **clustering** keeps related values together so ranges stay tight.
- **Persisted query results** are reused when the query text and the underlying data are unchanged. They are kept 24 hours; each reuse resets the clock, up to 31 days from the first run.
- **Scaling up** (larger size) helps a single heavy query (more memory, less spilling). **Scaling out** (multi-cluster warehouses, Enterprise Edition) helps concurrency — queued queries — not single-query speed.

## 2. Evidence

| Ask for | How to get it | What it shows |
|---|---|---|
| A query's operator breakdown | Query Profile (Snowsight) | Most expensive operators, pruning, spilling, exploding joins |
| Per-query history | `SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY` (latency up to 45 minutes), or the `INFORMATION_SCHEMA.QUERY_HISTORY` table function for recent queries | `execution_time`, `bytes_scanned`, `percentage_scanned_from_cache`, `partitions_scanned` vs `partitions_total`, `bytes_spilled_to_local_storage`, `bytes_spilled_to_remote_storage`, `queued_overload_time`, `queued_provisioning_time`, `warehouse_size`, `query_tag`, `credits_used_cloud_services` |
| Credits per warehouse | `SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY` | Which warehouses burn credits, and when |
| Table clustering health | `SYSTEM$CLUSTERING_INFORMATION('db.schema.table', '(col)')` | How well micro-partitions are clustered on a column |

```sql
-- Where credits went over the last 14 days, by warehouse and day
SELECT warehouse_name, DATE_TRUNC('day', start_time) AS day, SUM(credits_used) AS credits
FROM snowflake.account_usage.warehouse_metering_history
WHERE start_time >= DATEADD(day, -14, CURRENT_TIMESTAMP())
GROUP BY 1, 2
ORDER BY 1, 2;

-- Which recurring queries drive a warehouse's time
SELECT query_parameterized_hash, ANY_VALUE(query_text) AS sample_query, COUNT(*) AS runs,
       SUM(execution_time) / 1000 / 3600 AS exec_hours,
       AVG(partitions_scanned / NULLIF(partitions_total, 0)) AS avg_scan_ratio
FROM snowflake.account_usage.query_history
WHERE warehouse_name = 'BI_WH' AND start_time >= DATEADD(day, -7, CURRENT_TIMESTAMP())
GROUP BY 1
ORDER BY exec_hours DESC
LIMIT 20;
```

## 3. Diagnosis by symptom

### Symptom: credits doubled while business volume barely moved

**Discriminating check.** Compare `WAREHOUSE_METERING_HISTORY` by warehouse and hour before and after, then the warehouse's query mix in `QUERY_HISTORY`. Is the warehouse *busy* (execution time grew) or merely *awake* (credits accrue between sparse queries)?

**Common causes.**
- A frequent poller (dashboard refresh, monitoring query, BI extract) keeping a warehouse awake: each query resets the idle timer, and `AUTO_SUSPEND` longer than the polling interval means it never suspends.
- `AUTO_SUSPEND` set high or disabled (0 or NULL).
- A size increase that didn't make queries proportionally faster.
- Lost pruning: `partitions_scanned` close to `partitions_total` on large tables.
- Result-cache misses: queries whose text changes on every run (embedded timestamps), or tables that change constantly.
- Multi-cluster warehouses scaling out under a `STANDARD` policy for spiky load.

**Fixes, smallest first.** Shorten `AUTO_SUSPEND` on interactive and BI warehouses (60–300 seconds is common; mind the 60-second minimum on each resume); move pollers to a small dedicated warehouse or reduce refresh frequency; make repeated dashboard queries deterministic so the result cache can serve them; restore pruning or cluster large tables on their common filters; right-size by measuring runtime at each size; use the `ECONOMY` scaling policy where some queueing is acceptable; add resource monitors to cap credits.

**Estimate savings.** Credits = running hours × credits per hour for the size, from the metering history. Convert to money with the account's contracted credit price — never a remembered list price.

### Symptom: a query spills to remote storage

**Signals.** `bytes_spilled_to_remote_storage > 0`; long-running joins, sorts, or aggregations in the Query Profile.

**Discriminating check.** Is one operator exploding rows (a fan-out join) or is the data genuinely large for the warehouse's memory?

**Fixes.** Fix fan-out joins and filter early first; then run the query on a larger warehouse (more memory per query) and compare cost — a larger size that halves runtime costs the same and finishes sooner.

### Symptom: queries wait in queue

**Signals.** `queued_overload_time` high; users report sporadic slowness.

**Fixes.** Separate workloads onto their own warehouses; multi-cluster warehouses (Enterprise) to scale out for concurrency; reschedule batch work away from interactive peaks. A larger size does not fix queueing caused by concurrency alone.

### Symptom: selective queries on a large table scan most micro-partitions

**Signals.** Query Profile shows partitions scanned close to the total despite a selective filter.

**Fixes.** Filter directly on the column without wrapping it in a function; define a clustering key on the common filter columns for large, frequently queried tables (Automatic Clustering consumes credits — weigh it against the scan savings); consider search optimization for highly selective point lookups.

### Symptom: duplicates after a retried load

**Fixes.** Load through `MERGE` on the business key, or replace the affected date range inside one transaction (`BEGIN; DELETE …; INSERT …; COMMIT;`) so readers never see an empty window. Fix existing duplicates by rebuilding the range from a deduplicated query in a transaction, after cloning the table as a recovery point.

## 4. Design defaults

- One warehouse per workload class (ingestion, transformation, BI, ad hoc), sized by measurement, with `AUTO_SUSPEND` short for interactive use and `AUTO_RESUME` on.
- Resource monitors on every warehouse with an owner; tag queries (`QUERY_TAG`) so costs are attributable.
- Clustering keys only on large tables whose queries filter on predictable columns; check `SYSTEM$CLUSTERING_INFORMATION` before and after.
- Transient tables for easily rebuilt staging data (no Fail-safe storage cost); permanent tables for anything you'd need to recover.
- Prefer `TIMESTAMP_TZ` or `TIMESTAMP_LTZ` for instants; plain `TIMESTAMP` maps to `TIMESTAMP_NTZ` by default.
- Unquoted identifiers are uppercased; quote consistently or not at all.

## 5. Recovery primitives

- **Time Travel**: `SELECT … AT(TIMESTAMP => …)` or `BEFORE(STATEMENT => '<query_id>')`; `CREATE TABLE restored CLONE t AT(…)`; `UNDROP TABLE`. Retention is 1 day by default and can be set from 0 to 90 days on permanent objects (more than 1 day requires Enterprise Edition); transient and temporary objects keep at most 1 day.
- **Fail-safe** follows Time Travel for permanent objects and is recoverable only through Snowflake Support.
- **Zero-copy clones** before risky changes cost almost nothing until data diverges.

## 6. Review checklist

- **P0** — `DELETE` or `TRUNCATE` on production tables without a clone or a known Time Travel point; `DATA_RETENTION_TIME_IN_DAYS = 0` on tables that need recovery.
- **P1** — loads that append in retried jobs; `MERGE` sources not deduplicated on the key; business dates derived from `TIMESTAMP_NTZ` values whose zone is unknown.
- **P2** — warehouses with `AUTO_SUSPEND` disabled or far above the workload's idle gaps; one warehouse shared by BI and heavy batch; no resource monitors; clustering keys without evidence they pay off.
- **P3** — naming; inconsistent identifier quoting.
