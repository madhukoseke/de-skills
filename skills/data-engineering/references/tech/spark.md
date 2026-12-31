# Apache Spark and PySpark

Last verified: 2026-10-07 — Apache Spark 4.2 documentation and source; Spark 3.5 defaults noted where they differ. Managed platforms (Databricks, EMR, Dataproc, Glue) can override defaults, so read effective values from the Spark UI **Environment** tab before reasoning about configuration.

## Contents

1. Mental model
2. Evidence: what to ask for and how to read it
3. Error signatures
4. Diagnosis by symptom
5. Design defaults
6. Review checklist
7. Anti-patterns
8. Version-sensitive facts

## 1. Mental model

- An application is one driver plus executors. Each action starts a job; jobs split into **stages** at shuffle boundaries (`Exchange` in the plan); a stage runs one **task** per partition.
- **A stage takes as long as its slowest task.** 1,999 tasks of 15 seconds and one of 50 minutes is a 50-minute stage with idle executors. Read distributions (median versus max), not averages.
- Shuffles write map-side files and fetch them across the network on the reduce side. In join- and aggregation-heavy jobs, bytes shuffled usually dominate runtime more than bytes stored.
- **Adaptive Query Execution (AQE)**, on by default since 3.2, re-plans at stage boundaries from runtime statistics: it coalesces small shuffle partitions, converts sort-merge joins to broadcast or shuffled-hash joins, and splits skewed join partitions. It does not split skew in aggregations or windows, and it cannot rescue a scan that reads too much.
- **Memory.** The JVM heap is `spark.executor.memory`. Of it, (heap − 300 MiB) × `spark.memory.fraction` (0.6) is the unified region shared by execution (shuffles, joins, sorts, aggregations) and storage (cache); `spark.memory.storageFraction` (0.5) of that region is protected from eviction. Everything outside the heap — JVM overhead, off-heap and native memory, **Python worker processes** — must fit in `spark.executor.memoryOverhead` (default heap × 0.10, minimum 384 MiB; factor 0.40 for non-JVM jobs on Kubernetes). The container limit is the sum of overhead, heap, off-heap size, and `spark.executor.pyspark.memory`.
- **Worked example:** a 16 GiB heap gives (16,384 − 300) × 0.6 ≈ 9.4 GiB unified memory. With 4 cores, four concurrent tasks share it, roughly 2.4 GiB of execution memory each before spilling, and less if cached data occupies it.
- **Two different "out of memory" failures** need different fixes. The JVM heap runs out (`java.lang.OutOfMemoryError`), or the container exceeds its limit and the resource manager kills it (YARN "exceeding physical memory limits", Kubernetes exit 137) — often with a healthy heap, because Python, Arrow, or native memory grew.

## 2. Evidence: what to ask for and how to read it

### Spark UI

| Where | Look at | What it tells you |
|---|---|---|
| Jobs and Stages lists | Duration per stage, failed stages, stage attempts above 0 | Which stage dominates. Stage retries usually trace back to lost executors |
| Stage → Summary Metrics | Min, 25th, median, 75th, and max of Duration, GC Time, Input Size, Shuffle Read Size/Records, Shuffle Write, Spill (Memory), Spill (Disk), Peak Execution Memory, Scheduler Delay, Shuffle Read Fetch Wait Time | Max ≫ median *with* proportionally more data → skew. Max ≫ median with *similar* data → straggler. Spill → per-task memory pressure. High GC → heap pressure. High scheduler delay → saturated cluster or tiny tasks. High fetch wait → network or remote shuffle |
| Stage → Aggregated Metrics by Executor | Task time and failures per executor | One bad node or executor |
| Stage → Event Timeline | Idle executors during a long tail; executors added and removed | A tail means skew or stragglers; churn means dynamic allocation or failures |
| Executors tab | GC time, failed tasks, dead executors, storage memory | Heap pressure, flaky nodes, cache footprint |
| SQL / DataFrame tab | Plan graph with metrics per operator | Where rows explode (`number of output rows`), which operator spills (`spill size` on Sort or HashAggregate), exchange and broadcast sizes (`data size`), Python transfer (`data sent to Python workers`), write cost (`task commit time`, `job commit time`) |
| Environment tab | Effective configuration | What AQE, shuffle partitions, memory, and broadcast settings actually were |

### Physical plan

Get it with `df.explain("formatted")` or `EXPLAIN FORMATTED <query>`, and read bottom-up. With AQE, `AdaptiveSparkPlan isFinalPlan=false` is the initial plan; the final plan appears after execution (or in the SQL tab).

| Operator | What to check |
|---|---|
| `Scan parquet` / `FileScan` | `PartitionFilters` (did pruning happen?), `PushedFilters`, `ReadSchema` (only the needed columns?) |
| `Exchange hashpartitioning(key, n)` | A shuffle on `key`; count them — each is a full data movement |
| `BroadcastExchange` → `BroadcastHashJoin` | A broadcast join; the broadcast side must be genuinely small |
| `SortMergeJoin` | Both sides shuffled and sorted; normal for large-to-large equi-joins |
| `ShuffledHashJoin` | Both sides shuffled; one side built into a hash table per partition |
| `BroadcastNestedLoopJoin`, `CartesianProduct` | Non-equi or missing join condition — row-explosion and runtime risk |
| `HashAggregate`, `ObjectHashAggregate`, `SortAggregate` | `SortAggregate` appears when hash aggregation can't be used and is usually slower |
| `Window` | Its partition key is a skew risk |
| `Generate` | `explode` — rows multiply here |
| `BatchEvalPython`, `ArrowEvalPython` | Python UDF boundary: rows are serialized to Python workers |
| `InMemoryTableScan` | A cached relation is being used |
| `AQEShuffleRead coalesced`, `skewed`, `coalesced and skewed`, `local` | AQE coalesced partitions, split skewed partitions, or read shuffle files locally after switching to a broadcast join |
| `SortMergeJoin(skew=true)`, `ShuffledHashJoin(skew=true)` | AQE applied skew-join splitting to this join |

### Event logs and the History Server

- With `spark.eventLog.enabled=true`, a finished application can be analyzed offline. Since Spark 4.0 logs are zstd-compressed by default, and since 4.1 they also roll into a directory `eventlog_v2_<app-id>/` holding `events_<n>_<app-id>.zstd` files; Spark 3.5 defaulted to a single uncompressed file.
- Run `scripts/spark_eventlog_summary.py <file-or-directory>` to get per-stage task-time percentiles and skew ratio, spill, shuffle, GC share, failed tasks, and executor-loss reasons. It reads plain, gzip, and zstd logs, single files or rolling directories.
- History Server REST API (`http://<history-server>/api/v1/…`):
  - `applications/<app-id>/stages?withSummaries=true` — quantile summaries for every stage.
  - `applications/<app-id>/stages/<stage-id>/<attempt-id>/taskSummary?quantiles=0.01,0.5,0.99` — one stage's distribution.
  - `applications/<app-id>/stages/<stage-id>/<attempt-id>/taskList?sortBy=-runtime&length=20` — the slowest tasks, with host and metrics.
  - `applications/<app-id>/allexecutors` — includes dead executors and their removal reasons.
  - `applications/<app-id>/sql` and `applications/<app-id>/environment` — plans with metrics, and effective configuration.

## 3. Error signatures

Search the logs for the *first* failure; later errors are usually consequences.

| Message contains | Meaning | First check |
|---|---|---|
| `Container killed by YARN for exceeding physical memory limits` | The executor process (heap, overhead, Python, native) exceeded its YARN container | Non-heap growth — see "executor killed" below |
| `exited with exit code 137(SIGKILL, possible container OOM)` | The Kubernetes container was killed, usually for memory | Same as above |
| `exit code 52(JVM OOM)` (Kubernetes) or `java.lang.OutOfMemoryError: Java heap space` | The JVM heap is exhausted | Driver or executor log? Oversized partitions, skew, collected data, a huge broadcast, caching |
| `GC overhead limit exceeded` | The heap is nearly full and the JVM is thrashing in GC | Same as heap OOM; GC Time in the stage metrics |
| `bigger than spark.driver.maxResultSize` | Results sent to the driver exceed the limit (1g default) | `collect()`, `toPandas()`, large `take()` |
| `SparkOutOfMemoryError`, `UNABLE_TO_ACQUIRE_MEMORY` | An operator could not get execution memory | Partition size, skew, concurrent tasks per executor |
| `FetchFailedException`, `MetadataFetchFailedException` | Shuffle output couldn't be fetched — usually its executor died | Find the first executor loss and its reason |
| `No space left on device` | Executor local disk filled with shuffle or spill files | Spill and shuffle volume, skew, local disk size |
| `Python worker exited unexpectedly` | A Python worker crashed — commonly memory or a native library | Container memory, `spark.executor.pyspark.memory`, UDF memory use |
| A broadcast timeout naming `spark.sql.broadcastTimeout` | Building or shipping a broadcast exceeded the timeout (300 s default) | Real size and cost of the broadcast side; stale statistics |
| `failed 4 times` | `spark.task.maxFailures` (4) exhausted | The first attempt's underlying exception |
| `was preempted` | YARN preemption reclaimed the container | Queue capacity, preemption policy, spot capacity |
| `[CAST_INVALID_INPUT]`, `[ARITHMETIC_OVERFLOW]`, `[DIVIDE_BY_ZERO]` after an upgrade | ANSI mode is on by default since Spark 4.0 | Data that used to become NULL now fails; fix the data or expression |

## 4. Diagnosis by symptom

### Symptom: one or a few tasks run far longer than the rest

**Signals.** In the slowest stage, max duration far exceeds the median (AQE itself treats 5× the median as skewed); the event timeline shows idle executors during the tail.

**Discriminating check.** Compare max and median **Shuffle Read Size / Records** (or Input Size):
- Much more data in the slow tasks → **skew**: one key or partition carries far more data.
- Similar data → **straggler**: a slow node, GC pauses, or a slow external call. If slow tasks cluster on one host (Aggregated Metrics by Executor), suspect the node.

**Likely causes of skew**, most common first:
1. A hot join or grouping key — very often `NULL`, an empty string, `-1`, `'unknown'`, or a default or test account.
2. A window partitioned by a low-cardinality or hot column.
3. A skewed source: one large non-splittable file (gzip CSV or JSON) or an uneven upstream partition.
4. `explode` fanning out unevenly.

**Find the hot key:**

```python
from pyspark.sql import functions as F

(df.groupBy("customer_id").count()
   .orderBy(F.desc("count"))
   .show(20, truncate=False))
df.filter(F.col("customer_id").isNull()).count()
```

**Fixes, smallest first:**
1. **Null or sentinel keys in an inner join** never match, so filter them out before the join; results don't change.
2. **Null or sentinel keys in an outer join** must survive. Split them off, join the rest, and union them back:

   ```python
   keyed = orders.filter(F.col("customer_id").isNotNull())
   unkeyed = orders.filter(F.col("customer_id").isNull())
   enriched = (keyed.join(customers, "customer_id", "left")
               .unionByName(unkeyed, allowMissingColumns=True))
   ```

   Validate: for a left join, `enriched.count() == orders.count()`.
3. **Let AQE split it.** AQE skew-join handling (`spark.sql.adaptive.skewJoin.enabled`, default true) acts on sort-merge and shuffled-hash joins when a partition exceeds both `spark.sql.adaptive.skewJoin.skewedPartitionFactor` × the median size (5.0) and `spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes` (256 MB). It can split the left side of inner, cross, left outer, left semi, and left anti joins, and the right side of inner, cross, and right outer joins — not full outer joins. It also declines to split when doing so would add a shuffle (for example, when the join feeds another operator that needs the same partitioning), unless `spark.sql.adaptive.forceOptimizeSkewedJoin=true`. Confirm it worked: in the final plan the join prints as `SortMergeJoin(skew=true)` (or `ShuffledHashJoin(skew=true)`) above an `AQEShuffleRead skewed` or `coalesced and skewed` node, and the SQL tab shows a non-zero `number of skewed partitions`. If skewed partitions dominate but stay under 256 MB, lowering the threshold lets AQE act.
4. **Broadcast the small side** if it genuinely fits in executor and driver memory — no shuffle, no skew. A broadcast of a large table moves the problem to the driver and the network.
5. **Salt the hot keys** when AQE can't help (aggregations, windows, full outer joins): add a random salt to the hot keys only, aggregate in two phases, or replicate the matching small-side rows once per salt value.
6. **Fix the source:** split non-splittable files, repartition upstream, or choose a different partition key.

**Validate.** Max and median task duration and shuffle read converge; stage time drops; row counts and key aggregates match the old output.

**Prevent.** Track the null share and top-key share of join keys as a data-quality check, and record known hot keys in the dataset's contract.

### Symptom: heavy spill

**Signals.** Spill (Disk) is large; `spill size` shows on Sort or HashAggregate in the SQL tab; time goes to disk I/O.

**Discriminating check.** Is the spill in a few tasks (skew — fix that first) or spread across all tasks (partitions too large for per-task memory)?

**Causes.** Too few shuffle partitions or overly aggressive coalescing; skew; wide rows carried through shuffles; large `collect_list` or `collect_set` groups; many cores per executor splitting memory thin.

**Fixes, smallest first.** Drop unused columns before the shuffle; fix skew; make partitions smaller — lower `spark.sql.adaptive.advisoryPartitionSizeInBytes` (64 MB default) and raise the starting partition count (`spark.sql.adaptive.coalescePartitions.initialPartitionNum` or `spark.sql.shuffle.partitions`, 200 by default); then give each task more memory (fewer cores per executor, or larger executors).

**Validate.** Spill (Disk) near zero, stage time down, results unchanged.

### Symptom: executor killed or lost

Classify it with the error signatures first.

- **Container kill** (YARN physical memory, Kubernetes exit 137): the process exceeded its container while the heap may be fine. Usual culprits: Python workers (pandas UDFs, `applyInPandas`, large Arrow batches), off-heap or native memory, and one Python worker per running task. Fixes: raise `spark.executor.memoryOverhead` (or `spark.executor.memoryOverheadFactor`); bound Python with `spark.executor.pyspark.memory`; lower `spark.sql.execution.arrow.maxRecordsPerBatch` (10,000 default); run fewer cores per executor; keep pandas groups small enough to fit.
- **JVM heap OOM:** oversized partitions, skew, big collection aggregates, too much caching, a huge broadcast. Fix the data shape (skew, partition size) before adding memory.
- **No memory error:** preemption (`was preempted`), spot or preemptible reclaim, node failure, or heartbeat loss after long GC pauses. Check cluster and node events.

Lost executors cascade into fetch failures and stage retries; fix the first loss, not the fetch failures. **Validate** with a full run without executor loss and peak memory below the container limit with headroom.

### Symptom: driver out of memory or `maxResultSize` exceeded

**Causes.** `collect()`, `toPandas()`, or large `take()` on big data; broadcasts built from collected data; enormous plans from DataFrames built in loops; very high task counts.

**Fixes.** Write results to storage instead of collecting them; aggregate or `limit` before collecting; enable Arrow for `toPandas()` (`spark.sql.execution.arrow.pyspark.enabled`) and still bound the size; replace `withColumn` loops with one `select` or `withColumns`; checkpoint very long lineages. Raise `spark.driver.memory` or `spark.driver.maxResultSize` only for legitimate needs — the limit exists to protect the driver.

### Symptom: shuffle or row explosion

**Signals.** Shuffle write far exceeds input; `number of output rows` jumps at a join; `Generate` before an exchange; `BroadcastNestedLoopJoin` or `CartesianProduct` in the plan.

**Causes.** Many-to-many joins (duplicate keys on both sides); a slowly changing dimension joined without an as-of condition; a missing or non-equi join condition; exploded arrays.

This is a **correctness** problem before it is a performance one: totals are probably inflated. Check key uniqueness on the side that should be unique:

```python
dim.groupBy("customer_id").count().filter("count > 1").count()  # expect 0
```

**Fixes.** Deduplicate the dimension or select its current row; add the as-of predicate; aggregate before joining; replace nested-loop range joins with bucketed equi-joins.

### Symptom: the scan reads too much

**Signals.** Input Size far exceeds what the query needs; `FileScan` without `PartitionFilters`; `ReadSchema` lists every column; high `metadata time`; thousands of tiny input files.

**Causes.** A filter on a transformed partition column (`to_date(event_ts) = …` while the table is partitioned by `event_date`); schema inference on CSV or JSON; `SELECT *`; non-splittable compression; small files; predicates that can't push down (a UDF in the filter).

**Fixes.** Filter directly on the partition column; declare schemas; select columns early; compact small files; use columnar formats with splittable compression.

**Validate.** `PartitionFilters` populated; Input Size and runtime drop.

### Symptom: thousands of tiny tasks

**Signals.** Tasks of milliseconds each; Scheduler Delay is a large share of task time.

**Causes.** Many small input files; AQE coalescing disabled; shuffle partitions far above the data volume.

**Fixes.** Keep AQE coalescing on. On busy shared clusters, set `spark.sql.adaptive.coalescePartitions.parallelismFirst=false` so coalescing honors the 64 MB advisory size instead of only the 1 MB minimum — the tuning guide recommends this. Compact input files; raise `spark.sql.files.maxPartitionBytes` (128 MB default) for file scans.

### Symptom: a few huge tasks while cores sit idle

**Causes.** `repartition(1)` or `coalesce(1)` on large data; JDBC reads without partitioning (one connection, one task); one non-splittable file; too few partitions for the data.

**Fixes.** Partition JDBC reads with `partitionColumn`, `lowerBound`, `upperBound`, and `numPartitions` (which also caps connections to the source); use splittable formats; size output partition counts from target file size rather than `coalesce(1)`.

### Symptom: Python UDFs dominate

**Signals.** `BatchEvalPython` or `ArrowEvalPython` in the plan; large `data sent to Python workers`; Python workers busy while JVM CPU idles.

**Fixes.** Replace UDFs with built-ins from `pyspark.sql.functions` — most string, date, JSON, array, and map logic exists there. If Python is required, use vectorized pandas UDFs or Arrow-optimized Python UDFs (`spark.sql.execution.pythonUDF.arrow.enabled`, true by default from Spark 4.2, false through 4.1). Never call external services row by row.

### Symptom: broadcast problems

**Signals.** Broadcast timeouts; driver OOM while building a broadcast; large `data size` on `BroadcastExchange`; nested-loop joins.

**Causes.** A broadcast hint on a table that grew; missing or stale statistics making a large table look small; an expensive subquery on the build side; a non-equi join.

**Fixes.** Remove or correct the hint; refresh statistics (`ANALYZE TABLE … COMPUTE STATISTICS`); set `spark.sql.autoBroadcastJoinThreshold` (10 MB default; `-1` disables) deliberately; materialize an expensive build side first. Raising `spark.sql.broadcastTimeout` is a last resort.

### Symptom: high GC time

**Signals.** GC Time is a large share of task duration — many teams treat more than about 10% as a warning sign; that is a heuristic, not a Spark rule.

**Causes.** Too much data per task; caching deserialized objects; object-heavy UDFs; very large heaps without GC tuning.

**Fixes.** Smaller partitions; cache less, or cache serialized; drop columns early. Spark 4.x runs on JDK 17 with G1 as the default collector, and the tuning guide suggests raising `-XX:G1HeapRegionSize` for large heaps.

### Symptom: fetch failures and stage retries

**Signals.** `FetchFailedException`; stage attempts of 1 or more; executors lost shortly before.

**Cause.** Nearly always lost executors — memory kills, preemption, scale-in, node loss — taking shuffle files with them.

**Fixes.** Fix the executor losses first. With dynamic allocation, `spark.dynamicAllocation.shuffleTracking.enabled` (default true) avoids removing executors that still hold needed shuffle data; an external shuffle service (`spark.shuffle.service.enabled`) keeps shuffle files available after executors exit. On spot or preemptible capacity, use the platform's graceful decommissioning and keep shuffle-heavy stages on stable capacity.

### Symptom: too many small output files

**Signals.** Output partitions with hundreds or thousands of small files; slow downstream listing and planning. Measure with `scripts/file_layout_report.py`.

**Cause.** Each write task emits a file for every output partition value it holds, so files ≈ tasks × partition values.

**Fixes.** Cluster rows by the output partition columns before writing — `df.repartition("event_date")` gives one task per date (watch for a dominant date) — or use the `REBALANCE` hint (`/*+ REBALANCE(event_date) */`, or `df.hint("rebalance", "event_date")`), which lets AQE split oversized partitions (`spark.sql.adaptive.optimizeSkewsInRebalancePartitions.enabled`, default true). Cap file size with `spark.sql.files.maxRecordsPerFile` (0, meaning no limit, by default). Compact existing data with the table format's maintenance, such as Delta `OPTIMIZE` or Iceberg `rewrite_data_files`.

### Symptom: slow write or commit

**Signals.** High `task commit time` or `job commit time` in the SQL tab; stages finish, then the job stalls.

**Cause.** Rename-based output committers on object stores, where a rename is a copy.

**Fixes.** Use an object-store-aware committer (the Hadoop S3A committers such as the magic committer, or the EMRFS S3-optimized committer on EMR) or write through a table format (Delta, Iceberg, Hudi), which commits through metadata.

### Symptom: sudden plan regression on the same data

**Causes.** A broadcast became a sort-merge join (statistics changed, or a table grew past the threshold); AQE or a hint changed; an upgrade changed defaults; dynamic partition pruning or runtime bloom filters stopped applying.

**Fixes.** Diff the two plans; refresh statistics; restore the intended strategy with an explicit, commented hint as a stopgap; keep job configuration in code rather than cluster defaults so changes are reviewable.

### Symptom: results changed after upgrading to Spark 4.x

Spark 4.0 changed defaults that can change results or fail jobs:
- ANSI mode on (`spark.sql.ansi.enabled=true`): invalid casts, overflow, and division by zero raise errors instead of returning NULL.
- `CREATE TABLE` without `USING` follows `spark.sql.sources.default` instead of creating a Hive table.
- `spark.sql.legacy.timeParserPolicy` changed from `EXCEPTION` to `CORRECTED`.
- Inner CTE definitions now take precedence over outer ones.
- ORC writes default to zstd.
- JDBC type mappings changed for PostgreSQL, MySQL, Oracle, SQL Server, and DB2.

Spark 4.2 enables an order-independent shuffle checksum that reruns stages when retried shuffle output differs. The SQL migration guide lists the legacy flag for each change.

**Approach.** Dual-run old and new versions on the same inputs and reconcile (row counts, key aggregates, hash diffs) before switching. Use legacy flags only as a documented, temporary bridge.

### Symptom: an external system is the bottleneck

**Signals.** Tasks waiting on I/O; the source database's CPU pinned; HTTP 429 responses; a JDBC stage with one task.

**Fixes.** Partition and bound JDBC parallelism; batch writes (the JDBC `batchsize` option); move per-row API calls out of Spark, or into `mapPartitions` with batching, connection reuse, and rate limiting; read from replicas or off-peak.

### Symptom: stragglers on bad nodes

**Signals.** Slow tasks cluster on one host; reruns elsewhere are fast.

**Fix.** Speculation (`spark.speculation`, default false) relaunches slow tasks. Since 4.0 a task qualifies once 90% of the stage has finished (`spark.speculation.quantile`, 0.75 in 3.5) and it runs 3× slower than the median (`spark.speculation.multiplier`, 1.5 in 3.5). Enable it only when tasks are idempotent: speculative copies repeat any external side effects.

## 5. Design defaults

- **Partitioning.** Let AQE size shuffle partitions (64 MB advisory size, coalescing on); start file scans at the 128 MB default split. Move toward larger tasks when scheduler overhead shows and smaller ones when spill appears. Keep at least 2–3 tasks per core in the cluster, per the tuning guide.
- **Output files.** Target files in the hundreds of megabytes for analytic tables; see [storage-table-formats.md](storage-table-formats.md) for table-format targets and compaction.
- **Joins.** Let AQE choose; broadcast only genuinely small dimensions; keep statistics fresh; prefer equi-joins; check key uniqueness wherever grain matters.
- **Caching.** Cache a DataFrame only if several actions reuse it and it fits; `unpersist()` when done; a single action never needs a cache.
- **Python.** Built-in functions first; vectorized pandas or Arrow-optimized UDFs when Python is unavoidable.
- **Idempotent writes.** Dynamic partition overwrite (`spark.sql.sources.partitionOverwriteMode=dynamic`) or a table format's `MERGE` or `replaceWhere`, so a retried or rerun job reaches the same state. Keep wall-clock values (`current_timestamp()`) out of keys and partition values.
- **Configuration as code.** Set job-specific settings in the job's submit configuration or session builder, versioned with the code; record effective values in run logs.
- **Dynamic allocation** suits variable workloads on shared clusters; with shuffle tracking enabled (the default) it works without an external shuffle service.
- **Testing.** Keep transformations as pure functions from DataFrame to DataFrame; test with a local `SparkSession` and small fixtures; compare results with `pyspark.testing.assertDataFrameEqual` and `assertSchemaEqual` (in the 3.5 and 4.x docs).
- **Observability.** Emit rows in and out, bytes, and duration per run; enable and retain event logs so slow runs can be compared with good ones.

## 6. Review checklist

- **P0** — Credentials in code, config, or logs. An overwrite that can delete unrelated partitions (static mode) or whole tables. Non-idempotent appends in a job the scheduler can retry.
- **P1** — `collect()` or `toPandas()` on unbounded data. Joins that can fan out with no uniqueness check. Filters on the right-hand table in `WHERE` that turn a left join into an inner join. Non-deterministic logic (random values, wall-clock time, `first()` without ordering, `dropDuplicates` deciding which row survives) where results must be reproducible. Swallowed exceptions. Schema inference in production.
- **P2** — Python UDFs where built-ins exist. `repartition(1)` or `coalesce(1)` on large outputs. Hardcoded shuffle partitions fighting AQE. Caching without reuse. `withColumn` in loops. JDBC reads without partitioning. Configuration living only in cluster defaults.
- **P3** — Naming and structure; `count()` calls added for logging (each one runs a job).

## 7. Anti-patterns

| Pattern | Why it hurts | Instead |
|---|---|---|
| `collect()` or `toPandas()` on large data | Routes everything through the driver; OOM | Write to storage, aggregate first, or `take(n)` |
| Python UDF for logic built-ins cover | Serializes rows to Python; invisible to the optimizer | Built-in functions |
| `repartition(1)` before writing big data | One task does all the work | Size the partition count to target file size |
| Caching everything | Evicts useful data; OOM; stale results | Cache only reused, bounded DataFrames; unpersist |
| `count()` between steps for logging | Each count is a full job | Metrics from the write or listener |
| `withColumn` in a loop | Plan grows; analysis slows | One `select` or `withColumns` |
| Schema inference on CSV or JSON in production | Extra scan; types drift between runs | Explicit schemas |
| Static `mode("overwrite")` on partitioned tables | Deletes partitions missing from the new data | Dynamic partition overwrite or `MERGE` |
| Copying tuning values from a blog (`spark.sql.shuffle.partitions=2000`) | Helps one stage, hurts others; hides the root cause | Measure, then let AQE size partitions |
| Per-row external calls in UDFs | Rate limits, slowness, repeated side effects on retry | Batch in `mapPartitions`, or move out of Spark |
| `dropDuplicates()` to hide fan-out from a join | Masks a grain bug; picks rows arbitrarily | Fix the join or key |

## 8. Version-sensitive facts

| Setting or behavior | Spark 4.2 docs | Spark 3.5 |
|---|---|---|
| `spark.sql.adaptive.enabled` | true | true (default since 3.2) |
| `spark.sql.adaptive.advisoryPartitionSizeInBytes` | 64 MB | 64 MB |
| `spark.sql.adaptive.coalescePartitions.parallelismFirst` / `.minPartitionSize` | true / 1 MB | same |
| `spark.sql.adaptive.skewJoin.skewedPartitionFactor` / `.skewedPartitionThresholdInBytes` | 5.0 / 256 MB | same |
| `spark.sql.adaptive.forceOptimizeSkewedJoin` | false (since 3.3) | false |
| `spark.sql.autoBroadcastJoinThreshold` / `spark.sql.broadcastTimeout` | 10 MB / 300 s | same |
| `spark.sql.shuffle.partitions` / `spark.sql.files.maxPartitionBytes` | 200 / 128 MB | same |
| `spark.sql.files.maxRecordsPerFile` | 0 (no limit) | same |
| `spark.sql.sources.partitionOverwriteMode` | STATIC | STATIC |
| `spark.memory.fraction` / `spark.memory.storageFraction` | 0.6 / 0.5 | same |
| `spark.executor.memoryOverheadFactor` | 0.10 (0.40 for Kubernetes non-JVM jobs) | 0.10 |
| `spark.executor.minMemoryOverhead` | 384m (since 4.0) | fixed 384 MiB minimum |
| `spark.driver.maxResultSize` / `spark.task.maxFailures` | 1g / 4 | same |
| `spark.speculation` / `.multiplier` / `.quantile` | false / 3 / 0.9 | false / 1.5 / 0.75 |
| `spark.sql.ansi.enabled` | true | false |
| `spark.sql.execution.pythonUDF.arrow.enabled` | true (false through 4.1) | false |
| `spark.sql.execution.arrow.maxRecordsPerBatch` | 10000 | 10000 |
| `spark.dynamicAllocation.shuffleTracking.enabled` | true | true |
| `spark.eventLog.compress` / `.compression.codec` / `.rolling.enabled` | true / zstd / true (compression since 4.0, rolling since 4.1) | false / zstd / false |
| JVM | JDK 17 and G1 by default since 4.0 | — |

Sources: [sources.md](../sources.md) → Apache Spark.
