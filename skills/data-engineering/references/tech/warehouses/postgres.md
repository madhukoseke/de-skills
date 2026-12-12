# PostgreSQL — as a source, a serving database, or a small warehouse

Last verified: 2026-10-07 — PostgreSQL 18 documentation (resource and planner settings, MERGE, WITH queries, client timeouts, replication settings). CDC from PostgreSQL is covered in [batch-ingestion-cdc.md](../batch-ingestion-cdc.md).

## Contents

1. Mental model
2. Evidence
3. Diagnosis by symptom
4. Design defaults
5. Review checklist

## 1. Mental model

- A row store with **MVCC**: updates and deletes leave dead row versions that **vacuum** reclaims. Long-running transactions keep old versions visible and block cleanup, so tables bloat and queries slow down.
- The planner chooses scans and joins from **statistics** (`ANALYZE`, run automatically by autovacuum). Bad estimates — often after bulk loads — produce nested loops over millions of rows or sequential scans where an index would do.
- **Memory is per operation**: `work_mem` (4 MB by default) applies to each sort or hash operation, so one complex query (and its parallel workers) can use many multiples of it. When an operation exceeds `work_mem` it spills to temporary files.
- CTEs: a side-effect-free `WITH` query referenced once is folded into the parent query; referenced more than once, it is computed separately. `MATERIALIZED` and `NOT MATERIALIZED` override the default.
- As an analytics engine, PostgreSQL is single-node and row-oriented: excellent to the low hundreds of gigabytes with good indexes and partitioning, after which columnar or distributed engines usually win.

## 2. Evidence

| Ask for | It shows |
|---|---|
| `EXPLAIN (ANALYZE, BUFFERS) <query>` | Actual versus estimated rows per node, buffer reads, sort spills (`Sort Method: external merge  Disk`), the chosen join algorithm |
| `pg_stat_statements` (extension) | Which normalized queries consume the most total time, calls, and rows |
| `pg_stat_user_tables` — `seq_scan`, `idx_scan`, `n_dead_tup`, `last_autovacuum`, `last_autoanalyze` | Missing indexes, bloat, vacuum and analyze lag |
| `pg_stat_activity` — `state`, `xact_start`, `wait_event_type`, `wait_event` | Long transactions, `idle in transaction` sessions, lock waits |
| `pg_locks` joined to `pg_stat_activity` | Who blocks whom |
| `pg_replication_slots` | Inactive slots retaining WAL |

## 3. Diagnosis by symptom

### Symptom: a query is slow on a large table

**Discriminating checks** in `EXPLAIN (ANALYZE, BUFFERS)`: a large gap between estimated and actual rows (stale statistics or correlated columns); a sequential scan with a selective filter (missing or unusable index); `external merge Disk` sorts (work exceeding `work_mem`); nested loops over large inputs.

**Fixes.** `ANALYZE` after bulk loads; add an index that matches the filter (a B-tree on the filtered columns, a partial index for a common predicate, an expression index when the filter applies a function, BRIN for very large append-only tables filtered by time); raise `work_mem` for that session or role rather than globally; rewrite to filter before joining. Validate with `EXPLAIN (ANALYZE, BUFFERS)` before and after.

### Symptom: tables bloat and get slower over time

**Signals.** `n_dead_tup` high; `last_autovacuum` old; long-running or `idle in transaction` sessions in `pg_stat_activity`.

**Fixes.** End long transactions and set `idle_in_transaction_session_timeout` (and `statement_timeout` or `transaction_timeout` for analytics roles); tune autovacuum per table for high-churn tables; for append-mostly tables, partition by time and drop old partitions instead of deleting rows.

### Symptom: loads or DDL block applications

**Causes.** Lock conflicts: `ALTER TABLE` waiting behind a long query, then blocking everything behind it; large `DELETE` or `UPDATE` batches holding row locks.

**Fixes.** Set a short `lock_timeout` for DDL and retry; batch writes by key range; load into a new partition or table and attach or swap it.

### Symptom: extracts slow down the application

**Fixes.** Extract from a read replica; use logical replication or CDC instead of repeated full scans; cap extract parallelism; give extract roles a `statement_timeout`.

### Symptom: connections run out

**Fix.** Use a connection pooler (for example PgBouncer) in front of the database; bound pool sizes in jobs and BI tools; close idle connections.

## 4. Design defaults

- **As a source:** extracts from replicas, CDC through logical replication with monitored slots and a bounded `max_slot_wal_keep_size`, and timeouts on data-team roles.
- **As an analytics or serving store:** declarative partitioning by time; BRIN or B-tree indexes on time and filter columns; `COPY` for bulk loads, followed by `ANALYZE`; upserts with `INSERT … ON CONFLICT DO UPDATE` or `MERGE`.
- **Settings by measurement:** defaults such as `shared_buffers` (typically 128 MB), `maintenance_work_mem` (64 MB), and `random_page_cost` (4.0) are conservative; tune them per workload and validate with plans.
- Time as `timestamptz` for instants.

## 5. Review checklist

- **P0** — unscoped `DELETE` or `UPDATE` in production; dropping replication slots without a plan; long-running transactions in production jobs that block vacuum.
- **P1** — upserts without a unique constraint backing the conflict target; `NOT IN` over nullable columns; `timestamp` without time zone for instants; no `ANALYZE` after bulk loads.
- **P2** — missing indexes on large filtered tables; global `work_mem` increases instead of per-role ones; extracts against the primary; no connection pooling.
- **P3** — naming, unused indexes.
