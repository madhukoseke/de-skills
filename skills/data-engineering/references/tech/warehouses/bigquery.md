# BigQuery

Last verified: 2026-10-07 — Google Cloud BigQuery documentation (query syntax, partitioned and clustered tables, partition pruning, DML, time travel, pricing). Pair with [sql.md](../sql.md) for engine-neutral SQL.

## Contents

1. Mental model
2. Evidence
3. Diagnosis by symptom
4. Design defaults
5. Recovery primitives
6. Review checklist

## 1. Mental model

- Serverless: queries run on **slots** (units of compute) over columnar storage. Storage and compute are billed separately.
- **Two compute pricing models.** *On-demand* bills bytes processed per query (the first TiB per month is free); *capacity* bills slot-hours through BigQuery editions, with an autoscaler or commitments. The model decides what "optimizing" means: on-demand rewards reading fewer bytes; capacity rewards using fewer slot-seconds and avoiding contention. Check which one the project uses before estimating savings.
- **Bytes processed** come from the columns you reference across the partitions and blocks that survive pruning. `LIMIT` does not reduce bytes read on a table without clustering; selecting fewer columns does.
- **Partitioning** (time-unit column, ingestion time, or integer range) lets BigQuery skip whole partitions; **clustering** (up to four columns) sorts data within partitions so block pruning can skip more. Partitioning gives a firm cost estimate before the query runs; clustering's savings are known only afterwards.

## 2. Evidence

| Ask for | How to get it | What it shows |
|---|---|---|
| Bytes processed before running | `bq query --dry_run`, or the console's estimate | An upper bound on on-demand cost; whether pruning happens |
| A job's execution details | Console → job → Execution details (stages, timing, shuffle, rows per stage) | Which stage dominates; data movement; skewed stages |
| Job history and cost drivers | `` `region-us`.INFORMATION_SCHEMA.JOBS `` (use your region) — `total_bytes_processed`, `total_bytes_billed`, `total_slot_ms`, `cache_hit`, `query`, `user_email`, `referenced_tables`, `creation_time` | Which queries, users, and tables drive bytes or slots |
| Slot usage over time | `INFORMATION_SCHEMA.JOBS_TIMELINE` | Contention and queueing on capacity reservations |
| Table layout | `INFORMATION_SCHEMA.PARTITIONS`, `INFORMATION_SCHEMA.TABLE_STORAGE`, the table's partitioning and clustering spec | Partition sizes, skew, storage growth |

```sql
-- Top bytes-processed queries in the last 7 days (on-demand cost drivers)
SELECT user_email, query, total_bytes_processed / POW(1024, 4) AS tib_processed,
       total_slot_ms / 1000 / 3600 AS slot_hours, cache_hit
FROM `region-us`.INFORMATION_SCHEMA.JOBS
WHERE creation_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
  AND job_type = 'QUERY' AND statement_type != 'SCRIPT'
ORDER BY total_bytes_processed DESC
LIMIT 20;
```

## 3. Diagnosis by symptom

### Symptom: a query scans the whole table despite a date filter

**Signals.** Dry-run bytes equal the table size; the job's bytes processed don't change with the date range.

**What prunes.** A filter on the partitioning column with a *constant* expression: range comparisons (`order_date >= '2026-09-01'`), and supported functions with constant arguments — `DATE()`, `DATE_TRUNC`, `TIMESTAMP_TRUNC`, `DATE_ADD`/`SUB`, `TIMESTAMP_ADD`/`SUB`, `EXTRACT` of `DATE` or `YEAR`, and `FORMAT_TIMESTAMP` with `%F`, `%Y-%m-%d`, or `%Y%m%d`. So `WHERE DATE(event_ts) = '2026-10-01'` *does* prune on a table partitioned by `event_ts`.

**What prevents pruning.**
- Comparing to a subquery or another column: `WHERE ts = (SELECT MAX(ts) FROM …)`, `WHERE ts >= ts2`.
- Arithmetic on the column: `WHERE ts + INTERVAL 1 DAY > CURRENT_TIMESTAMP()` — move the arithmetic to the constant side: `WHERE ts > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY)`.
- Unsupported functions: `EXTRACT(MONTH FROM ts) = 3`, `FORMAT_DATE('%Y-%m-%d %H', ts) = …`.
- `OR` between the partition filter and other predicates.

**Fixes.** Rewrite the predicate as a constant range on the partitioning column; compute dynamic bounds first (a script variable or a parameter) and pass them in as constants; set `require_partition_filter` on large tables so unfiltered queries fail instead of billing a full scan.

**Validate.** Dry-run bytes before and after; the reduction should match the share of partitions excluded.

### Symptom: the bill or slot usage jumped

**Discriminating check.** Group `INFORMATION_SCHEMA.JOBS` by user, query text, and referenced table for the periods before and after.

**Common causes.** A new dashboard or scheduled query repeatedly scanning raw tables; a query that lost pruning; `SELECT *` on wide tables; a backfill; repeated scans from un-materialized intermediate steps; cache misses (non-deterministic functions or changed tables invalidate cached results).

**Fixes.** Point dashboards at aggregated or materialized tables; restore pruning; select only needed columns; schedule heavy work under a reservation; set `--maximum_bytes_billed` on scheduled and ad-hoc jobs as a guardrail; use custom quotas to cap daily bytes per user or project.

### Symptom: DML is queued or fails with "Too many DML statements outstanding"

**Cause.** BigQuery runs up to 2 mutating DML statements (`UPDATE`, `DELETE`, `MERGE`) concurrently per table and queues up to 20 more; beyond that, statements fail.

**Fixes.** Batch changes into fewer, larger statements (one `MERGE` per load window instead of row-level updates); write per-partition loads with `WRITE_TRUNCATE` to a partition decorator (`dataset.table$20261001`) instead of DML; serialize writers per table in the orchestrator.

### Symptom: UPDATE or DELETE fails on freshly streamed rows

**Cause.** Rows written within the last 30 minutes through the Storage Write API's REST interface can't be modified by DML; rows written through its gRPC interface can.

**Fix.** Let corrections land in a later batch, write through gRPC, or apply corrections in a downstream modeled table rather than the streaming landing table.

### Symptom: duplicates after an orchestrator retry

**Cause.** A load job or `INSERT` appended the same data twice.

**Fixes.** Make each run overwrite its own partition — a load or query job with `WRITE_TRUNCATE` targeting the partition decorator, which replaces that partition atomically — or `MERGE` on a business key. To repair existing duplicates without an empty window, rebuild each affected partition from a deduplicated query and write it back with `WRITE_TRUNCATE` to the same decorator, after taking a table snapshot.

### Symptom: queries are slow on a capacity reservation

**Discriminating check.** `INFORMATION_SCHEMA.JOBS_TIMELINE` — are jobs waiting for slots (contention), or is one job's stage dominating (skew or a heavy shuffle)?

**Fixes.** Separate workloads into reservations or assignments; schedule batch away from interactive peaks; fix the heavy stage (pre-aggregate, prune, cluster) before buying slots.

## 4. Design defaults

- **Partition** large tables by the date most queries filter on; **cluster** by up to four columns used in selective filters or joins, most selective first. Prefer clustering over partitioning when partitions would be small (roughly under 10 GB) or when you need finer granularity than partitions allow.
- Set `require_partition_filter` on large partitioned tables and a partition expiration where retention allows.
- Use `TIMESTAMP` for instants and `DATETIME` only for civil time with no zone; derive business dates with `DATE(ts, '<zone>')`.
- Load idempotently: per-partition `WRITE_TRUNCATE` or `MERGE`; never append in a retried job.
- Materialize what dashboards query; cache only helps when queries and tables don't change.
- Guard costs: `--maximum_bytes_billed`, custom quotas, and dry runs in CI for heavy scheduled queries.
- Storage: datasets can bill logical or physical (compressed) bytes, and unmodified data moves to cheaper long-term storage. Fetch current prices from the pricing page instead of quoting them from memory.

## 5. Recovery primitives

- **Time travel**: query any point within the dataset's time-travel window (seven days by default; configurable) with `FOR SYSTEM_TIME AS OF`, and restore deleted or overwritten tables within it. Fail-safe retention follows the window for disaster recovery through support.
- **Table snapshots and clones**: `CREATE SNAPSHOT TABLE backup CLONE source` (optionally `FOR SYSTEM_TIME AS OF …`) before risky changes — zero-copy until data diverges.
- **Partition-level replace**: write corrected rows to `table$YYYYMMDD` with `WRITE_TRUNCATE` to fix one partition atomically.

## 6. Review checklist

- **P0** — `DELETE` or `UPDATE` without a partition-scoped predicate on large production tables; loads that append in retried jobs; dropping tables or datasets without a snapshot.
- **P1** — partition filters that can't prune (subqueries, arithmetic, `OR`); business dates computed in UTC when the business runs in another zone; `MERGE` sources not deduplicated on the key.
- **P2** — `SELECT *` on wide tables; dashboards on raw tables; missing `require_partition_filter`; no clustering on large, selectively filtered tables; no cost guardrails on scheduled queries.
- **P3** — naming, unneeded CTE nesting.
