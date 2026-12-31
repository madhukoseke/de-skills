# Batch, ingestion, and CDC — ETL/ELT, incremental loads, change data capture, APIs, files, backfills

Last verified: 2026-10-07 — Debezium stable documentation (PostgreSQL and MySQL connectors), PostgreSQL replication settings; TOAST handling re-checked 2026-11-08 against Debezium 3.7. Patterns here are engine-neutral; dialect details are in [sql.md](sql.md) and the warehouse files.

## Contents

1. Mental model
2. Evidence
3. Diagnosis by symptom
4. Patterns
5. Design defaults
6. Review checklist
7. Facts

## 1. Mental model

- **Every load has a replay contract.** Ask of each step: *if I rerun yesterday, what happens?* The answer must be "the same result" — that property (idempotency) is what makes retries, backfills, and recovery safe.
- **Three ways to get changes from a source:**
  - *Full extract* — simple and self-correcting, but cost grows with history and it loads the source.
  - *Incremental by watermark* — `updated_at > last_watermark`; cheap, but misses hard deletes, rows whose timestamps don't change, and late or clock-skewed updates unless you re-read a correction window.
  - *Log-based CDC* — reads the database's change log (PostgreSQL logical replication, MySQL binlog); captures inserts, updates, and deletes in commit order with low source load, at the price of connector operations and log-retention risk.
- **ELT versus ETL.** Land raw data first and transform in the warehouse (ELT) when the warehouse is the main compute engine and raw history is valuable; transform before loading (ETL) when data must be filtered, masked, or reshaped before it may land.
- **Raw, then modeled.** Keep an immutable or replayable raw layer so models can be rebuilt after bugs; make published models idempotent functions of the raw layer.

## 2. Evidence

| Ask for | It answers |
|---|---|
| Row counts per hop (source, landing, staging, model) for the affected window | Where rows were lost or multiplied |
| Watermark values stored by the pipeline and the source's max timestamps | Whether incremental logic skipped data |
| CDC connector status, lag, and source log position (LSN, binlog position) | Whether capture is behind, stuck, or restarting |
| Replication slot state and retained WAL on PostgreSQL (`pg_replication_slots`) | Whether an inactive slot is filling the source disk |
| API request logs: status codes, pagination cursors, `Retry-After` headers | Gaps, duplicates, throttling |
| File manifests or object listings with sizes and timestamps | Partial uploads, reprocessed files, missing files |

## 3. Diagnosis by symptom

### Symptom: duplicates right after a CDC pipeline starts

**Cause.** The initial snapshot and the change stream overlap: rows changed during the snapshot appear in both.

**Fix.** Apply changes with a deterministic winner per key — the highest source position (LSN, binlog position, or the connector's ordering metadata), then operation order — and upsert. Debezium marks snapshot rows with `op = "r"` and stream rows with `c`, `u`, and `d`; treat the snapshot as the baseline and let later positions win.

### Symptom: rows deleted at the source still appear downstream

**Causes.** Watermark incremental loads never see hard deletes; CDC delete events (`op = "d"`) or tombstones are filtered out or ignored by the merge.

**Fixes.** With CDC, apply deletes explicitly, under the same highest-position rule as updates, and keep each deleted key as a tombstone: a hard delete forgets the position, so a late older change brings the row back ([sql.md](sql.md) §4 has the `MERGE`). Without CDC, reconcile keys periodically: compare the full set of source keys with the target and remove or flag the missing ones.

### Symptom: large text or JSON columns turn into a placeholder string after CDC updates

**Cause.** PostgreSQL stores large values out of line (TOAST). With the default `REPLICA IDENTITY DEFAULT`, an `UPDATE` that leaves a TOASTed column unchanged doesn't carry that value, so Debezium emits the placeholder set by `unavailable.value.placeholder` instead. An apply job that copies `after` verbatim overwrites good data with the placeholder.

**Fixes.** Either set `ALTER TABLE … REPLICA IDENTITY FULL` (TOAST values then arrive in `before` and `after`, at the cost of more WAL per update and delete), or make the merge keep the target's current value whenever the incoming value equals the placeholder. Verify by counting target rows that contain the placeholder.

### Symptom: incremental loads miss late updates

**Cause.** `updated_at > last_watermark` with an exact cutoff — transactions that commit after the extract reads but carry an earlier timestamp, equal timestamps, or source clock skew fall through.

**Fixes.** Re-read a correction window (`updated_at >= last_watermark - lookback`) and deduplicate on key plus version; store the watermark only after the load commits; prefer CDC when correctness matters.

### Symptom: the source database slows down during extracts

**Causes.** Full-table scans at peak hours; too many parallel connections; long-running transactions holding locks or bloating MVCC.

**Fixes.** Extract from a read replica; partition extracts by key ranges with a capped connection count; schedule off-peak; move to log-based CDC.

### Symptom: the PostgreSQL source disk fills up

**Cause.** A logical replication slot whose consumer stopped (connector down or stuck) keeps WAL indefinitely: `max_slot_wal_keep_size` defaults to -1, unlimited. A slot can also hold WAL when monitored tables are quiet while others change, because the connector's confirmed position doesn't advance.

**Fixes.** Restore the consumer or drop the abandoned slot (⚠️ DESTRUCTIVE for that connector's position — it will need a new snapshot); set `max_slot_wal_keep_size` to bound the risk; enable Debezium heartbeats (`heartbeat.interval.ms`, with a heartbeat table added to the publication) so positions advance; alert on retained WAL per slot.

### Symptom: an API pipeline has gaps or duplicates

**Causes.** Offset-based pagination over a changing dataset (rows shift between pages); missing the last page on a timeout; retries without idempotent writes; ignoring HTTP 429 and `Retry-After`.

**Fixes.** Cursor- or keyset-based pagination ordered by a stable key; checkpoint the cursor after each page lands; upsert on the record key; back off on 429 honoring `Retry-After`; overlap time windows slightly and deduplicate.

### Symptom: a file was loaded twice, partially, or not at all

**Causes.** Processing started before an upload finished; no record of processed files; reruns that reprocess everything; landing paths that mix incoming and processed files.

**Fixes.** Trigger on a completion marker or manifest (for example a `_SUCCESS` file or a manifest listing files and checksums); keep a ledger of processed files keyed by path plus size or ETag; load each file idempotently (replace the partition it belongs to); quarantine malformed files instead of failing the whole batch.

### Symptom: a load breaks after a source schema change

**Fixes.** Land raw data in a schema-tolerant form (keep unknown fields); validate against the contract at the boundary and quarantine violations; apply additive changes automatically and route breaking ones through review ([topics/contracts-schema-evolution.md](../topics/contracts-schema-evolution.md)).

### Symptom: a backfill disrupted daily runs or overwrote good data

**Fixes.** Backfill into a staging table, reconcile, then swap or merge partitions; cap concurrency in its own pool; process newest-first or oldest-first deliberately; pause the daily job for the affected partitions, or make both write paths idempotent on the same keys. Plan with `assets/backfill-plan.md`.

## 4. Patterns

- **Watermark incremental with lookback** — read `[last_watermark − lookback, now)`, deduplicate by key and version, `MERGE` into the target, then advance the watermark to the maximum version seen. Lookback covers late commits and clock skew.
- **CDC apply** — per key, keep the change with the highest source position, counting the position already stored on the target row; apply `c`/`u`/`r` as upserts and `d` as tombstones; store the last applied position with the data, so restarts resume without gaps or duplicates.
- **Snapshot → stream handoff** — record the log position at snapshot start; stream from that position; resolve overlap with the "highest position wins" rule. Debezium's incremental snapshots let you re-snapshot tables while streaming continues.
- **Partition replace** — compute a whole partition (a day, a source file's date) and replace it atomically. The simplest idempotent load for append-only facts.
- **Reconciliation after every load** — counts per partition between source and target, and periodic key-set comparison for mutable sources (`scripts/dq_sql.py reconcile`).

## 5. Design defaults

- Idempotent loads (partition replace or `MERGE`) everywhere a scheduler can retry.
- A raw layer that can replay history; models rebuilt from it.
- Log-based CDC for mutable operational databases where deletes and freshness matter; watermark incremental with lookback otherwise; full extracts only for small or self-correcting tables.
- Extract from replicas, with capped parallelism and off-peak schedules.
- Watermarks and connector positions stored transactionally with the data they describe.
- Explicit delete handling, chosen per table: tombstones wherever changes can arrive late or be replayed; hard deletes only where order is guaranteed or the whole key set is rebuilt.
- Contracts at the landing boundary, with quarantine for violations.
- Freshness and volume checks on every landed table.

## 6. Review checklist

- **P0** — appends in retried jobs; dropping replication slots or resetting connector offsets without a plan; loads that overwrite whole tables when only partitions changed.
- **P1** — incremental logic without a correction window; deletes ignored, or applied without comparing source positions; offset pagination over changing data; watermarks advanced before the load commits; no completion marker for file ingestion.
- **P2** — no reconciliation; extracts against primaries at peak; no alert on replication lag or retained WAL; no quarantine for malformed records.
- **P3** — naming of landing paths and staging tables.

## 7. Facts

| Fact | Value | Source |
|---|---|---|
| Debezium `snapshot.mode` | `initial` by default; `no_data` never snapshots | Debezium PostgreSQL connector |
| Debezium change events | Envelope with `before`, `after`, `source`, `op` (`c`, `u`, `d`, `r` for snapshot reads), and timestamps | Debezium PostgreSQL connector |
| Debezium snapshot options | Initial, ad hoc, incremental (chunked, while streaming), and blocking snapshots | Debezium PostgreSQL connector |
| Debezium heartbeats | `heartbeat.interval.ms`; the heartbeat table must be in the publication | Debezium PostgreSQL connector |
| Debezium unchanged TOAST values | Under `REPLICA IDENTITY DEFAULT`, replaced by the `unavailable.value.placeholder` value; under `FULL`, present in `before` and `after` | Debezium PostgreSQL connector (verified 2026-11-08) |
| MySQL CDC prerequisites | `binlog_format = ROW`, `binlog_row_image = FULL` | Debezium MySQL connector |
| PostgreSQL `max_slot_wal_keep_size` | -1 by default (slots may retain unlimited WAL) | PostgreSQL replication settings |
