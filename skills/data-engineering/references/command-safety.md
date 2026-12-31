# Command safety

Last verified: 2026-10-07 — AWS CLI v2, Apache Hadoop (core-default), Delta Lake, Apache Iceberg, Apache Kafka 4.3, Snowflake, BigQuery, PostgreSQL documentation. Check exact syntax for your version before running anything.

Use this before suggesting any command or statement that deletes, overwrites, truncates, drops, resets, expires, or revokes.

## The protocol

1. **Scope** — name the exact target: environment, account or project, database, table, partition range, topic, bucket prefix. No wildcards in production.
2. **Dry run or count** — run the read-only twin first: a `SELECT COUNT(*)` with the identical predicate, a listing of the same path, a tool's dry-run flag. Show the expected count.
3. **Recovery point** — take or confirm a snapshot, clone, backup, time-travel timestamp or version, exported offsets, or object versioning, and check that its retention outlasts the operation and its validation.
4. **Execute narrowly** — smallest batch first (one partition, one day), inside a transaction where the engine supports it.
5. **Validate** — counts, checksums, or reconciliation match expectations before moving to the next batch.
6. **Rollback** — state the exact command that undoes it.

In the response, label the step **⚠️ DESTRUCTIVE**, say what is irreversible, and put the reversible alternative first when one exists.

## Catalog

| Operation | What can go wrong | Safer pattern |
|---|---|---|
| `DELETE` / `UPDATE` | Predicate wider than intended; mass loss | Run `SELECT COUNT(*)` with the same `WHERE` first. In engines with transactions, run inside `BEGIN … COMMIT` and inspect before committing. Batch by partition. To fix bad rows, prefer an atomic partition replace from a corrected query, or writing corrected data to a new table and swapping, over delete-then-reload. |
| `TRUNCATE` / `DROP TABLE` | Irreversible once time travel or undrop retention passes; some engines cannot undo at all | Rename or swap instead. Snapshot or clone first. Check the engine's recovery window before relying on it. |
| `INSERT OVERWRITE` / Spark `mode("overwrite")` on a partitioned table | With Spark's default `spark.sql.sources.partitionOverwriteMode=STATIC`, an overwrite can replace partitions the new data does not contain | Set `spark.sql.sources.partitionOverwriteMode=dynamic` for partition-scoped overwrite, or use a table format's `MERGE` or Delta `replaceWhere`. List the partitions the write will touch before running it. |
| Delta `VACUUM` | Deletes files that time travel and `RESTORE` depend on | Run `VACUUM … DRY RUN` first. Keep retention at least as long as your longest-running reader and recovery window. |
| Iceberg `expire_snapshots` / `remove_orphan_files` | Removes rollback points; orphan cleanup can delete files an in-flight write still needs | `remove_orphan_files` with `dry_run => true` first. Keep `older_than` safely beyond your longest write and recovery window. |
| `rm -rf`, `hdfs dfs -rm -r`, `aws s3 rm --recursive`, `gcloud storage rm -r` | Permanent object deletion unless versioning, soft delete, or trash applies | List the same path first. `aws s3 rm` supports `--dryrun`. HDFS trash is off by default (`fs.trash.interval=0`); confirm it is enabled before counting on it, and never pass `-skipTrash`. Confirm bucket versioning or soft delete. Prefer moving to a quarantine prefix. |
| Kafka `kafka-consumer-groups.sh --reset-offsets` | Reprocessing (duplicates) or skipping (loss) | Record current offsets with `--describe` (or `--export`) first. Without `--execute` the command only previews the new offsets. Stop the consumers — the group must be inactive — scope by `--topic` (and partitions), review the preview, then rerun with `--execute`. |
| Kafka topic deletion or retention cuts | Unrecoverable loss of unconsumed or replayable data | Confirm every consumer group's lag is zero and no replay need exists; snapshot to object storage first. |
| Dropping, renaming, or retyping columns | Downstream consumers break, often silently | Add the new column, dual-write, migrate consumers, deprecate, then drop. Check lineage for every consumer first. |
| Backfills into production tables | Overwrites good data; cost and capacity spikes | Backfill into a staging table, reconcile, then swap or merge. Start with one partition. Cap concurrency so daily runs keep their capacity. |
| Deleting clusters, warehouses, or buckets | Loss of data, configuration, logs, and audit trail | Export configuration, confirm nothing attached still holds data, require explicit confirmation of the exact name. |
| Credential rotation or revocation | Outage for every consumer of the credential | Rotate with an overlap window (old and new both valid), move consumers, verify, then revoke. |
| Force-pushing pipeline repositories | Loses the history of what ran in production | Use `--force-with-lease`; protect deploy branches. |

## Recovery primitives

Know the recovery window before you need it; each depends on retention settings.

| System | Recovery mechanism |
|---|---|
| Delta Lake | `DESCRIBE HISTORY` to find a good version; `RESTORE TABLE t TO VERSION AS OF <v>` or `TO TIMESTAMP AS OF <ts>`; reading `VERSION AS OF` for inspection. Bounded by `VACUUM` retention. |
| Apache Iceberg | Inspect the `snapshots` metadata table; `CALL <catalog>.system.rollback_to_snapshot('db.t', <snapshot_id>)`; time-travel reads by snapshot or timestamp. Bounded by snapshot expiry. |
| Snowflake | Time Travel queries with `AT` / `BEFORE`; `CREATE TABLE … CLONE … AT(...)`; `UNDROP TABLE`. Bounded by the object's `DATA_RETENTION_TIME_IN_DAYS`. |
| BigQuery | `FOR SYSTEM_TIME AS OF` reads within the dataset's time-travel window; table snapshots and clones; `bq query --dry_run` to estimate bytes before running. |
| PostgreSQL | Transactions (`BEGIN … ROLLBACK`); point-in-time recovery from base backups plus WAL archives, if configured. |
| Object storage | S3 versioning, GCS soft delete and object versioning, Azure Blob soft delete and versioning — only if enabled before the deletion. |
| Kafka | Offsets are recoverable only if you exported them; data only within topic retention. |
