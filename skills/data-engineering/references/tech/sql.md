# SQL — correctness, patterns, and optimization on any engine

Last verified: 2026-10-07 — SQL semantics; dialect notes checked against BigQuery, Snowflake, Amazon Redshift, Apache Spark 4.2 SQL, Trino 483, PostgreSQL, and DuckDB 1.4 documentation; Redshift `MERGE` and `TRY_CAST` checked 2026-12-29. Engine-specific tuning, plans, and cost live in `warehouses/<engine>.md`.

## Contents

1. Mental model
2. Evidence: reading plans
3. Diagnosis by symptom
4. Patterns that are correct by construction
5. Optimizing without changing results
6. Dialect differences that bite
7. Review checklist

## 1. Mental model

- **Logical evaluation order:** FROM and JOIN → WHERE → GROUP BY and aggregation → HAVING → window functions → QUALIFY → SELECT list → DISTINCT → ORDER BY → LIMIT. Consequences: `WHERE` cannot see window results (use `QUALIFY` or a subquery); `DISTINCT` runs after window functions; `LIMIT` without `ORDER BY` returns an arbitrary subset.
- **Optimizers rearrange physically and preserve semantics** — pushing predicates down, reordering joins, pruning partitions. They depend on cardinality estimates; stale statistics produce bad join orders, the wrong build side, and memory-hungry plans.
- **In columnar engines, cost follows bytes read and bytes moved.** Each column you select is read; joins, aggregations, and sorts move data between workers. Rows processed per operator matter far more than the length of the query.
- **Three-valued logic:** any comparison with NULL is UNKNOWN, and `WHERE` keeps only TRUE rows. Most surprising SQL results trace back to this.

## 2. Evidence: reading plans

Ask for the plan with runtime statistics, not only estimates (engine commands are in the warehouse files). Then read:

| Look at | What it tells you |
|---|---|
| Rows and bytes read per scan, against table size | Whether pruning and projection worked |
| Partitions, files, or micro-partitions scanned versus total | How effective pruning was |
| Rows out of each join versus rows in | Fan-out (output far above the larger input) or filtering |
| Estimated versus actual rows | Stale statistics, which lead to bad join choices |
| Join algorithm and build side | A hash join building on a huge input, a nested loop, a broadcast of a large table |
| Spill or disk use per operator | Memory pressure — skewed partitions or wide rows |
| Repartition / exchange steps and per-worker times | Data movement; one worker doing most of the work |
| Time per stage or step | Where the time actually goes |

## 3. Diagnosis by symptom

### Symptom: totals are too high after a join

**Signals.** Sums or counts exceed the source; the row count after the join exceeds the fact rows.

**Discriminating check.** Is the join key unique on the side that should be unique?

```sql
SELECT customer_id, COUNT(*) AS n
FROM dim_customer
GROUP BY customer_id
HAVING COUNT(*) > 1
ORDER BY n DESC
LIMIT 20;
```

**Causes.** A many-to-many join; a type-2 dimension joined without its validity window; duplicates in the dimension from a bad load; joining at mismatched grain (order lines to order-level metrics).

**Fixes.** An as-of join (pattern below) or a current-row flag; deduplicate the dimension; aggregate both sides to the same grain before joining.

**Validate.** For a many-to-one join, the fact row count is unchanged after the join, and totals reconcile to the source.

### Symptom: rows vanish after a filter is added to a LEFT JOIN

**Cause.** A predicate on the right-hand table in `WHERE` rejects the NULL-extended rows, so the join behaves as an inner join.

```sql
-- Drops orders without a matching active promotion — probably unintended
SELECT o.order_id, p.code
FROM orders o
LEFT JOIN promotions p ON p.promo_id = o.promo_id
WHERE p.active = TRUE;

-- Keeps every order; only active promotions attach
SELECT o.order_id, p.code
FROM orders o
LEFT JOIN promotions p ON p.promo_id = o.promo_id AND p.active = TRUE;
```

If inner semantics are intended, write `INNER JOIN` so the intent is visible.

### Symptom: `NOT IN` returns no rows

**Cause.** The subquery returned at least one NULL; `x NOT IN (…, NULL)` is never TRUE.

```sql
-- Returns nothing once refunds.order_id contains a NULL
SELECT order_id FROM orders WHERE order_id NOT IN (SELECT order_id FROM refunds);

-- Correct anti-join
SELECT o.order_id
FROM orders o
WHERE NOT EXISTS (SELECT 1 FROM refunds r WHERE r.order_id = o.order_id);
```

### Symptom: counts are off around midnight or by a few hours

**Causes.** Naive timestamps read in different zones; deriving the business date in UTC instead of the business zone; daylight-saving transitions; mixing instant and civil time types.

**Fix.** Store instants in UTC with a zone-aware type and derive business dates with an explicit zone: `DATE(ts, 'America/New_York')` in BigQuery, `CONVERT_TIMEZONE('UTC', 'America/New_York', ts)` in Snowflake and Redshift, `ts AT TIME ZONE 'America/New_York'` in PostgreSQL and Trino, `from_utc_timestamp(ts, 'America/New_York')` or the session time zone in Spark.

**Validate.** Compare hourly counts around the boundary between source and target.

### Symptom: results differ between runs

**Causes.** Ties in `ROW_NUMBER()` or `ORDER BY`; `LIMIT` without `ORDER BY`; `first()` or `ANY_VALUE` used to pick "the" row; approximate functions; non-deterministic functions (`RAND()`, current time); floating-point sums whose order varies.

**Fix.** Order by a total order (add tie-breakers down to a unique column), use exact functions, and pass time in as a parameter.

### Symptom: the query scans far more than it needs

**Causes.** Wrapping the partition or cluster column in a function or cast, or comparing it to a non-constant expression, which prevents pruning in many engines; `SELECT *` on columnar tables; no clustering for selective filters; scanning the same large table several times through repeated CTE references.

**Fix.** Filter on the raw partition column with constant bounds; select only needed columns; cluster or sort by the common selective filters; check in the plan whether repeated CTEs are evaluated more than once — engines differ on materializing versus inlining CTEs.

### Symptom: a join is slow, spills, or runs out of memory

**Causes.** Join explosion; a skewed key; the wrong build side from stale statistics; a cross join from a missing condition; range or inequality joins.

**Fix.** Check fan-out and key skew first; filter and aggregate before joining; refresh statistics; rewrite range joins as equi-joins on buckets plus a range filter.

### Symptom: an incremental load misses late or updated rows

**Cause.** `WHERE updated_at > (SELECT MAX(updated_at) FROM target)` misses rows that arrive late, rows with an equal timestamp, and sources whose clocks lag.

**Fix.** Re-read a correction window (lookback), deduplicate on key plus version, and `MERGE` with `>=` comparisons — or consume a change log.

### Symptom: new errors after an engine upgrade or migration

**Cause.** Stricter ANSI semantics (Spark 4.0 enabled ANSI mode by default): invalid casts, overflow, and division by zero raise errors where they used to return NULL.

**Fix.** Make intent explicit: `NULLIF` for division, and lenient casts where bad input is expected (`SAFE_CAST` in BigQuery; `TRY_CAST` in Snowflake, which accepts only string input, and in Redshift, which still raises an error for type pairs it doesn't support; `try_cast` in Spark and Trino). Quarantine the rows that fail instead of hiding them.

## 4. Patterns that are correct by construction

**Latest row per key** — deterministic deduplication:

```sql
SELECT *
FROM events
QUALIFY ROW_NUMBER() OVER (
  PARTITION BY event_id
  ORDER BY updated_at DESC, ingestion_seq DESC   -- total order: ties cannot pick a random row
) = 1;
```

Without `QUALIFY` (PostgreSQL, Trino), wrap it:

```sql
SELECT * FROM (
  SELECT e.*, ROW_NUMBER() OVER (
           PARTITION BY event_id ORDER BY updated_at DESC, ingestion_seq DESC) AS rn
  FROM events e
) t
WHERE rn = 1;
```

**As-of join to a type-2 dimension** — the version valid at the event's time, on half-open intervals:

```sql
SELECT f.order_id, f.amount, d.segment
FROM fact_orders f
LEFT JOIN dim_customer d
  ON  d.customer_id = f.customer_id
  AND f.order_ts >= d.valid_from
  AND f.order_ts <  d.valid_to        -- current rows carry a far-future valid_to, never NULL
```

**Running totals with an explicit frame** — without `ROWS`, the default frame with `ORDER BY` is usually `RANGE … CURRENT ROW`, which includes tied rows:

```sql
SUM(amount) OVER (
  PARTITION BY account_id
  ORDER BY txn_ts, txn_id
  ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
```

**Safe division:** `revenue / NULLIF(orders, 0)`.

**Sessionization** — a new session after 30 minutes of inactivity (ANSI interval syntax; adjust intervals for your dialect):

```sql
WITH flagged AS (
  SELECT user_id, event_ts,
         CASE WHEN LAG(event_ts) OVER w IS NULL
                OR event_ts > LAG(event_ts) OVER w + INTERVAL '30' MINUTE
              THEN 1 ELSE 0 END AS new_session
  FROM events
  WINDOW w AS (PARTITION BY user_id ORDER BY event_ts)
)
SELECT user_id, event_ts,
       SUM(new_session) OVER (PARTITION BY user_id ORDER BY event_ts
                              ROWS UNBOUNDED PRECEDING) AS session_seq
FROM flagged;
```

**Incremental upsert with a correction window** — the newest source version of each key wins, including over a stored or deleted row:

```sql
MERGE INTO analytics.orders AS t
USING (
  SELECT order_id, status, amount, change_seq, _op = 'D' AS is_deleted
  FROM staging.order_changes
  WHERE _loaded_at >= :last_watermark - INTERVAL '2' DAY   -- re-read late arrivals
  QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY change_seq DESC) = 1
) AS s
ON t.order_id = s.order_id
WHEN MATCHED AND s.change_seq > t.change_seq THEN          -- one check covers updates and deletes
  UPDATE SET status = s.status, amount = s.amount,
             change_seq = s.change_seq, is_deleted = s.is_deleted
WHEN NOT MATCHED THEN                                      -- a delete that arrives first is stored too
  INSERT (order_id, status, amount, change_seq, is_deleted)
  VALUES (s.order_id, s.status, s.amount, s.change_seq, s.is_deleted);
```

- **Why deleted keys stay, as tombstones.** `WHEN MATCHED … THEN DELETE` fails twice when changes arrive late: with no version check, an old delete removes a newer row; and once a row is gone nothing records its version, so an older update inserts it again.
- **Tradeoff.** Readers must filter `is_deleted = FALSE`, usually through a view. Purge a tombstone only after its older changes can no longer arrive, counting replays and backfills. When a delete must also erase personal data, clear the other columns and keep the key, version, and flag.
- **`change_seq`** is the source's own order: a log position or row version. With only `updated_at`, use that, knowing that changes sharing a timestamp have no reliable order. Fill it on existing rows first, because a comparison with NULL never updates.
- **Redshift** accepts no `AND` condition and no subquery in `MERGE`: stage the winning rows in a table, delete from it those that don't beat the target, then merge.

Rerunning it with the same input leaves the table unchanged — that is the idempotency test.

**Type-2 dimension maintenance** (PostgreSQL dialect; run both statements in one transaction, with `stg_customer` deduplicated to one row per customer):

```sql
-- 1. Close current rows whose tracked attributes changed
UPDATE dim_customer d
SET valid_to = s.change_ts, is_current = FALSE
FROM stg_customer s
WHERE d.customer_id = s.customer_id
  AND d.is_current
  AND (d.segment IS DISTINCT FROM s.segment OR d.region IS DISTINCT FROM s.region);

-- 2. Insert a current version for new and changed customers
INSERT INTO dim_customer (customer_id, segment, region, valid_from, valid_to, is_current)
SELECT s.customer_id, s.segment, s.region, s.change_ts, TIMESTAMP '9999-12-31 00:00:00', TRUE
FROM stg_customer s
LEFT JOIN dim_customer d ON d.customer_id = s.customer_id AND d.is_current
WHERE d.customer_id IS NULL;
```

**Recursive hierarchy with a depth guard** (support for `WITH RECURSIVE` varies by engine):

```sql
WITH RECURSIVE tree AS (
  SELECT id, parent_id, 1 AS depth FROM org_units WHERE parent_id IS NULL
  UNION ALL
  SELECT o.id, o.parent_id, t.depth + 1
  FROM org_units o JOIN tree t ON o.parent_id = t.id
  WHERE t.depth < 50          -- stops cycles and runaway depth
)
SELECT * FROM tree;
```

## 5. Optimizing without changing results

**Usually safe:** filtering on the raw partition column; selecting only needed columns; pre-aggregating before a join when grain allows; replacing a correlated subquery with a join when the key is unique; deduplicating once in a subquery instead of `COUNT(DISTINCT)` over many columns; materializing an intermediate that several steps reuse.

**Can change results — say so, then prove equivalence:**
- `UNION` ↔ `UNION ALL` (duplicates).
- Adding or removing `DISTINCT`.
- `NOT IN` ↔ `NOT EXISTS` or `LEFT JOIN … IS NULL` (NULLs).
- Moving predicates across outer joins; switching inner ↔ outer joins.
- Approximate aggregates; sampling.
- Changing time-zone or timestamp-type handling; float ↔ decimal.
- Adding `LIMIT` without `ORDER BY`.

**Prove equivalence** with row counts, per-key aggregates, and a full-row comparison: hash each normalized row, count rows per hash on both sides, and full-outer-join the counts. This handles duplicates and works on engines without `EXCEPT ALL` — BigQuery, for example, supports only `EXCEPT DISTINCT`. `scripts/dq_sql.py reconcile` prints it for your dialect.

## 6. Dialect differences that bite

| Behavior | BigQuery | Snowflake | Redshift | Spark / Databricks | Trino / Athena | PostgreSQL | DuckDB |
|---|---|---|---|---|---|---|---|
| `QUALIFY` | Yes | Yes | Yes | Yes (Spark 4.2 docs) | No | No | Yes |
| `MERGE` | Yes | Yes | Yes, without `AND` conditions | Yes, on Delta or Iceberg tables | Yes, for connectors that support it | 15+ | 1.4+ |
| `7 / 2` on integers | 3.5 (FLOAT64); `DIV()` for integers | 3.5 | 3 (truncates) | 3.5; `div` for integers | 3 | 3 | 3.5; `//` for integers |
| Null-safe equality | `IS NOT DISTINCT FROM` | `IS NOT DISTINCT FROM`, `EQUAL_NULL` | Documented as unsupported; use `COALESCE` or `CASE` | `<=>`, `IS NOT DISTINCT FROM` | `IS NOT DISTINCT FROM` | `IS NOT DISTINCT FROM` | `IS NOT DISTINCT FROM` |
| Conditional count | `COUNTIF(c)` | `COUNT_IF(c)` | `SUM(CASE WHEN c THEN 1 ELSE 0 END)` | `count_if(c)`, `FILTER (WHERE c)` | `count_if(c)`, `FILTER (WHERE c)` | `COUNT(*) FILTER (WHERE c)` | `count_if(c)`, `FILTER (WHERE c)` |
| Truncate to month | `DATE_TRUNC(d, MONTH)` | `DATE_TRUNC('month', d)` | `DATE_TRUNC('month', d)` | `date_trunc('month', d)` | `date_trunc('month', d)` | `date_trunc('month', d)` | `date_trunc('month', d)` |
| Division by zero without error | `SAFE_DIVIDE(a, b)` | `DIV0(a, b)` returns 0; `DIV0NULL` | `a / NULLIF(b, 0)` | `try_divide(a, b)` | `try(a / b)` | `a / NULLIF(b, 0)` | `a / NULLIF(b, 0)` |
| Lenient cast | `SAFE_CAST` | `TRY_CAST` (string input only) | `TRY_CAST` (supported type pairs only) | `try_cast` | `try_cast` | No built-in | `TRY_CAST` |
| Instant vs. civil time | `TIMESTAMP` is an instant; `DATETIME` is civil | `TIMESTAMP_TZ` / `LTZ` / `NTZ`; plain `TIMESTAMP` maps to `NTZ` by default | `TIMESTAMPTZ` / `TIMESTAMP` | `TIMESTAMP` (session-zone instant) / `TIMESTAMP_NTZ` | `timestamp with time zone` / `timestamp` | `timestamptz` / `timestamp` | `TIMESTAMPTZ` / `TIMESTAMP` |
| `||` or `CONCAT` with a NULL input | NULL | NULL | NULL | NULL; `concat_ws` skips NULLs | NULL | `||` gives NULL; `concat()` skips NULLs | `||` gives NULL; `concat()` skips NULLs |

Other traps: `DATE_TRUNC` argument order (BigQuery puts the date first); identifier case-folding (Snowflake uppercases unquoted names, PostgreSQL lowercases them); `EXCEPT ALL` and `INTERSECT ALL` are missing in some engines; empty string versus NULL handling in legacy-warehouse migrations.

## 7. Review checklist

- **P0** — a `DELETE`, `UPDATE`, or `MERGE` whose predicate can touch more than intended; a full-table overwrite in a partitioned load.
- **P1** — joins without a uniqueness guarantee on the "one" side; `NOT IN` over nullable columns; right-table predicates in the `WHERE` of a `LEFT JOIN`; non-deterministic deduplication; a `MERGE` that deletes or updates without comparing versions; naive timestamps or business dates derived in the wrong zone; incremental logic with no correction window; money in floating point; a semantic change in an "optimization" without proof of equivalence.
- **P2** — `SELECT *` at boundaries; functions on partition columns; repeated scans of the same large table; `COUNT(DISTINCT)` over wide keys where a deduplicating subquery would do; missing tests for grain and keys.
- **P3** — formatting, naming, CTE structure.

Related: [lenses/correctness.md](../lenses/correctness.md), [anti-patterns.md](../anti-patterns.md) AP01, AP11, AP19–AP23.
