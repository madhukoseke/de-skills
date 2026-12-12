# Storage and table formats — Parquet, Avro, ORC, Iceberg, Delta Lake, Hudi, object storage

Last verified: 2026-10-07 — Apache Iceberg docs (configuration, Spark procedures, maintenance), Delta Lake docs (utility commands, optimizations), Apache Spark 4.2 data-source docs. Engine-specific behavior lives in the warehouse and Spark files.

## Contents

1. Mental model
2. Evidence
3. Diagnosis by symptom
4. Design defaults
5. Table-format facts
6. Review checklist

## 1. Mental model

- **File formats.** Parquet and ORC are columnar: they store per-column chunks with min/max statistics, so readers fetch only needed columns and skip row groups or stripes whose ranges can't match a filter. Avro is row-oriented with an embedded schema — good for landing and streaming, poor for analytics.
- **Table formats** (Iceberg, Delta Lake, Hudi) add a metadata layer over files: atomic commits, snapshots, schema and partition evolution, time travel, and concurrent writers with conflict detection. A table is the current snapshot's set of files; a commit swaps the snapshot atomically.
- **Every file costs.** Planning lists or reads metadata per file, each open is a request, and each task handles some number of files. Millions of tiny files make planning slow, reads request-bound, and object-store request bills large — even when total bytes are small.
- **Maintenance is part of the design.** Table formats accumulate snapshots, delete files, and small files; compaction, snapshot expiry, and orphan cleanup must run on a schedule, and their retention settings bound how far back you can recover.
- **Object stores are not file systems.** Listing is slow and paginated; renames are copies; request rates are limited per key prefix. Modern table formats avoid listing and renames by tracking files in metadata.

## 2. Evidence

| Ask for | How | It shows |
|---|---|---|
| File count and size distribution per partition | `scripts/file_layout_report.py` on a recursive listing (`aws s3 ls --recursive`, `gcloud storage ls -l -r`, `hdfs dfs -ls -R`, or a local path) | Small files, skewed partitions, partition explosion |
| Iceberg table health | Metadata tables: `<table>.files`, `<table>.snapshots`, `<table>.manifests`, `<table>.partitions` | Files per partition, snapshot count, delete-file buildup |
| Delta table health | `DESCRIBE DETAIL` (file count, size), `DESCRIBE HISTORY` (operations and metrics) | File counts, write patterns, maintenance history |
| Reader behavior | The engine's scan metrics (files read, bytes, metadata time) | Whether pruning and skipping work |

## 3. Diagnosis by symptom

### Symptom: queries got slower or costlier as the table grew; files are tiny

**Signals.** Thousands of files per partition averaging a few MB or less; high metadata or planning time; on per-request billing, request costs climbing.

**Causes.** High-parallelism writes into many partition values (files ≈ tasks × partition values); frequent small appends (streaming micro-batches, hourly loads into daily partitions); over-fine partitioning (by hour, or by a high-cardinality column); merge-on-read delete files accumulating.

**Fixes.** Cluster rows by the output partition columns before writing (in Spark, `repartition` or the `REBALANCE` hint by those columns); coarsen partitions; compact on a schedule — Iceberg `rewrite_data_files` (bin-pack or sort), Delta `OPTIMIZE` (optionally `ZORDER BY`, or liquid clustering), Hudi clustering and compaction; for streams, compact downstream of the landing table rather than shrinking batch intervals.

**Validate.** Rerun `scripts/file_layout_report.py`: median file size near the target, files per partition down; planning time and scan requests down.

### Symptom: queries read far more data than the filter implies

**Causes.** The filter column isn't the partition column (or is wrapped in an expression the engine can't map to partitions); data isn't clustered on the filter column, so row-group or file statistics span the whole range; statistics missing for the column.

**Fixes.** Iceberg hidden partitioning (`days(ts)`, `bucket(n, id)`) lets filters on the raw column prune; sort or Z-order data on common filters during compaction; in Delta, Z-order or liquid clustering; keep partition counts modest and rely on file-level statistics for finer skipping.

### Symptom: time travel or rollback fails — "file not found"

**Cause.** Maintenance removed the files: Delta `VACUUM` (default retention 7 days; never runs automatically), Iceberg `expire_snapshots` (by default removes snapshots older than 5 days, keeping at least 1) or `remove_orphan_files`.

**Fix and prevention.** Set retention to cover the longest recovery window and the longest-running reader before you need it; never disable Delta's retention check (`spark.databricks.delta.retentionDurationCheck.enabled`) on production tables. Note that `VACUUM` also deletes files in directories Delta doesn't manage under the table path.

### Symptom: concurrent writers fail with commit conflicts

**Causes.** Two jobs rewriting the same partitions or files (compaction overlapping with `MERGE` or `DELETE`, overlapping backfills).

**Fixes.** Partition work so concurrent writers touch disjoint partitions; schedule compaction away from heavy writes or limit it to cold partitions; retry commits with backoff (formats retry automatically up to configured limits); serialize writers per table where needed.

### Symptom: updates and deletes are slow, or reads slowed after many updates

**Cause.** Copy-on-write rewrites whole files per change (slow writes, fast reads); merge-on-read writes delete files (fast writes, reads slow until compaction). Iceberg defaults to copy-on-write for deletes, updates, and merges.

**Fix.** Choose per table: copy-on-write for read-heavy tables with batched updates; merge-on-read for frequent small updates, with regular compaction to fold deletes back in.

### Symptom: object-store requests throttled (for example S3 503 Slow Down)

**Cause.** Request rates concentrated on one key prefix — many small files under one prefix, or many readers listing the same paths.

**Fixes.** Fewer, larger files; table formats that avoid listing; spread request load across prefixes; back off and retry with jitter.

## 4. Design defaults

- **Columnar files for analytics** (Parquet or ORC) with a modern codec; Avro or JSON only at the landing edge.
- **Target file sizes in the hundreds of megabytes** for analytic tables (Iceberg's default target is 512 MB); small files are the most common lakehouse performance problem.
- **Partition coarsely**, by the column most queries filter on, so that partitions stay large; cluster or sort within partitions for finer skipping. Avoid partitioning by high-cardinality columns.
- **Prefer a table format** (Iceberg, Delta, Hudi) over bare files for anything updated, consumed by several engines, or needing recovery.
- **Schedule maintenance** with the table: compaction, snapshot expiry, orphan cleanup, manifest or checkpoint compaction — with retention settings written down as recovery guarantees.
- **Idempotent writes**: overwrite partitions or `MERGE` on keys; table formats make both atomic.
- **Schema evolution** additive by default; type changes and renames through the format's evolution features, with consumers checked first.
- **Choose by ecosystem**: Iceberg for multi-engine interoperability through catalogs; Delta where the Spark and Databricks ecosystem dominates (Delta UniForm can expose Iceberg metadata); Hudi for upsert-heavy CDC with incremental pulls. Check the engines and catalog your organization runs before choosing.

## 5. Table-format facts

| Fact | Value | Source |
|---|---|---|
| Iceberg `write.target-file-size-bytes` | 512 MB (delete files: 64 MB) | Iceberg configuration |
| Iceberg default `format-version` | 2 (since 1.4.0) | Iceberg configuration |
| Iceberg `write.delete.mode`, `write.update.mode`, `write.merge.mode` | copy-on-write | Iceberg configuration |
| Iceberg snapshot expiry defaults | `history.expire.max-snapshot-age-ms` 5 days; `expire_snapshots` `older_than` 5 days ago, `retain_last` 1 | Iceberg configuration and Spark procedures |
| Iceberg maintenance procedures | `expire_snapshots`, `remove_orphan_files`, `rewrite_data_files` (bin-pack, sort, z-order, Hilbert), `rewrite_manifests`; migration with `migrate`, `snapshot`, `add_files` | Iceberg Spark procedures |
| Delta `VACUUM` | Default retention 7 days; not automatic; removes unmanaged files under the table path | Delta utility commands |
| Delta log retention | `delta.logRetentionDuration` 30 days | Delta utility commands |
| Delta layout optimizations | `OPTIMIZE` (bin-packing), `ZORDER BY`, auto compaction, optimized write, liquid clustering, deletion vectors | Delta optimizations docs |
| Spark Parquet / ORC write codecs | Parquet snappy; ORC zstd (since Spark 4.0) | Spark 4.2 configuration, SQL migration guide |

## 6. Review checklist

- **P0** — `VACUUM` or snapshot expiry with retention shorter than the recovery window; retention checks disabled; deleting table directories directly instead of through the format.
- **P1** — writes producing thousands of small files per partition with no compaction; partitioning by high-cardinality columns; concurrent writers on the same partitions without conflict handling; schema changes that break readers.
- **P2** — no scheduled maintenance; row formats used for analytic serving; missing clustering on large tables with selective filters.
- **P3** — naming and layout conventions.
