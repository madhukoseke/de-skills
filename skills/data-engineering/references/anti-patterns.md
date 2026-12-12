# Anti-patterns

Explain why a pattern is risky and when it is acceptable; a label alone teaches nothing. IDs are stable so `scripts/scan_antipatterns.py` can cite them. Scanner hits are candidates — confirm each one in context before reporting it.

## Contents

- Compute and Spark: AP02–AP05, AP09, AP10, AP16
- SQL and correctness: AP01, AP11, AP19–AP23
- Reliability and operations: AP06, AP08, AP15, AP17, AP18, AP24–AP32
- Architecture and governance: AP07, AP12–AP14

| ID | Pattern | Why it hurts | Instead | Acceptable when |
|---|---|---|---|---|
| AP01 | `SELECT *` at durable boundaries | Upstream schema changes leak to consumers; columnar engines scan columns nobody needs | Explicit column lists in models, views, and exports | Ad-hoc exploration |
| AP02 | `collect()` or `toPandas()` on large data | Routes everything through one machine; driver OOM | Aggregate or limit first; write results to storage | Small, bounded results such as lookup lists or samples |
| AP03 | Python UDF where a built-in exists | Serialization to Python workers; invisible to the optimizer | Built-in functions; vectorized UDFs when Python is unavoidable | The logic truly has no native equivalent |
| AP04 | `repartition(1)` / `coalesce(1)` on large output | One task does all the work | Size the partition count from target file size | Tiny output that an external consumer needs as one file |
| AP05 | Millions of tiny files | Listing and planning overhead; slow reads; per-request cost | Cluster before writing; compaction; coarser partitions | Transient staging data that is compacted soon after |
| AP06 | Unbounded or immediate retries | Retry storms against struggling dependencies; repeated side effects | Bounded exponential backoff with jitter, on idempotent operations | Never |
| AP07 | Hardcoded credentials | Leak through version control, logs, and screenshots | A secret manager or workload identity | Never |
| AP08 | Full-table daily reloads without justification | Cost and runtime grow with history | Incremental processing with a lookback window | Small tables; sources that cannot provide changes and are cheap to reread; a periodic full refresh to correct drift |
| AP09 | Broadcast hints on tables that grew | Driver and executor OOM; network blowup | Let AQE decide; broadcast only measured small sides | A dimension that is small and stays small |
| AP10 | Caching everything | Memory pressure, evictions, stale results | Cache reused, bounded data and unpersist it | Interactive iteration |
| AP11 | Large unpartitioned, unclustered tables filtered by date | Every query scans everything | Partition or cluster by the common filters | Small tables |
| AP12 | One DAG controlling everything | Large blast radius; slow parsing; unclear ownership | Domain-scoped DAGs with explicit cross-DAG dependencies (datasets or assets) | A handful of pipelines in a very small team, split as it grows |
| AP13 | Business logic scattered across DAGs, BI tools, and notebooks | Metrics disagree; fixes land in one copy only | One tested transformation layer, with a semantic layer for metrics | Prototypes |
| AP14 | Consumed datasets without contracts | Silent breakage downstream | Contracts with compatibility checks in CI | Internal scratch tables |
| AP15 | Swallowed exceptions (`except: pass`) | Failures look like success; data goes missing silently | Fail loudly, or quarantine with a metric and an alert | Never on data paths |
| AP16 | Repartitioning without a reason | An extra shuffle with no benefit | Measure; repartition for output layout or parallelism you can name | — |
| AP17 | Bare `INSERT` / append in retried jobs | Duplicates on the first retry | Partition overwrite or `MERGE` on a key | Append-only logs with a downstream deduplication key |
| AP18 | Wall-clock time (`now()`) in business logic | Reruns and backfills produce different results | The run's logical date or data interval | Audit columns such as `ingested_at` |
| AP19 | Non-deterministic deduplication | A different row survives on each run | A total order in `ROW_NUMBER()` | — |
| AP20 | `NOT IN` over a nullable subquery | Returns zero rows once a NULL appears | `NOT EXISTS` | The subquery column is provably non-null |
| AP21 | Outer-join filters in `WHERE` | Turns a `LEFT JOIN` into an inner join | Put right-table predicates in `ON` | Inner semantics are intended — then write `INNER JOIN` |
| AP22 | Floating point for money | Rounding errors accumulate | `DECIMAL` with a defined scale | Analytics with an explicit error tolerance |
| AP23 | Naive timestamps | Off-by-hours and daylight-saving bugs | Store UTC in zone-aware types; convert at the edge | — |
| AP24 | Accidental catch-up over long history | A surprise backfill storm | An explicit catch-up policy and bounded backfills | Intentional backfills with concurrency caps |
| AP25 | Heavy work at DAG-parse time (top-level database or API calls) | Slows or stalls the scheduler for every DAG | Do the work inside tasks | — |
| AP26 | Sensors or waits holding worker slots indefinitely | Slot starvation; queued work everywhere | Timeouts, reschedule or deferrable modes, event-driven triggers | Short, bounded waits |
| AP27 | Streaming without a dead-letter path | One poison message stalls the stream or is dropped | A dead-letter queue with alerting and replay | — |
| AP28 | Claiming end-to-end exactly-once | Duplicates appear at a non-transactional boundary | State the guarantee per boundary; make sinks idempotent | Every boundary is transactional and verified |
| AP29 | Manual production hotfixes and environment drift | Behavior that nobody can reproduce | Every change through version control and CI | Documented break-glass, reconciled afterwards |
| AP30 | Testing only in production | Consumers find the bugs | Unit, contract, and integration tests plus staging data | Canaries as an extra layer, never the only one |
| AP31 | Network calls without timeouts | A hung connection blocks the task and its worker slot with no error; Requests waits forever by default | Connect and read timeouts on every client call, with a task-level timeout as a backstop | — |
| AP32 | Static overwrite of a partitioned table | With Spark's default static mode, an overwrite can delete partitions the new data doesn't contain | Dynamic partition overwrite, `replaceWhere`, or `MERGE`; list the partitions a write will touch before running it | The new data is the complete table and a full rebuild is intended |
