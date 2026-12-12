# Streaming — Kafka, Pub/Sub, Kinesis, Event Hubs, Flink, Spark Structured Streaming, Beam/Dataflow

Last verified: 2026-10-07 — Apache Kafka 4.3 configuration and operations docs; Google Cloud Pub/Sub (subscription properties, exactly-once delivery) and Dataflow (streaming modes); Amazon Kinesis Data Streams quotas; Azure Event Hubs scalability and quotas; Pub/Sub replay and the Flink 2.3 Kafka sink's fault tolerance re-checked 2026-11-08. Processor APIs (Flink, Spark, Beam) change between majors — check the version in use.

## Contents

1. Mental model
2. Delivery guarantees, boundary by boundary
3. Evidence
4. Diagnosis by symptom
5. Design defaults
6. Platform notes
7. Review checklist
8. Version-sensitive facts

## 1. Mental model

- **Event time** is when something happened; **processing time** is when the pipeline sees it. Windows and aggregations that matter to the business use event time; the gap between the two is where late data lives.
- A **watermark** is the processor's estimate that no events older than time *T* will still arrive. Windows close when the watermark passes their end (plus any allowed lateness). Records behind the watermark are late: dropped, sent to a side output, or used to update results, depending on configuration.
- **Ordering** exists only within a partition, shard, or ordering key. Global order across partitions does not exist without a single partition.
- **Parallelism** is bounded by partitions or shards: one partition is consumed by at most one member of a consumer group.
- **Replay** needs two things: data still within retention, and a position (offset, sequence number, snapshot) to rewind to.
- **Backpressure**: the slowest stage — often the sink — sets the throughput of the whole pipeline. Lag is the visible symptom.

## 2. Delivery guarantees, boundary by boundary

"Exactly once" is a property of each boundary, not of a pipeline. State what holds where:

| Boundary | What the guarantee depends on |
|---|---|
| Producer → broker | Producer acknowledgments and idempotence. Kafka producers default to `acks=all` and `enable.idempotence=true`, which prevents duplicates from producer retries within a session — not duplicates from application-level resends |
| Broker → processor | When positions are committed: committing **after** processing gives at-least-once (duplicates on restart); committing **before** gives at-most-once (loss on crash) |
| Processor state | Checkpoints (Flink, Spark) or the runner (Dataflow's default exactly-once mode) make *internal* state consistent after failures |
| Processor → sink | Only transactional sinks (Kafka transactions, two-phase-commit sinks, transactional table commits) or idempotent writes (upsert by a stable key) carry exactly-once *effects* across this boundary. A plain append to a database or object store after a retried batch duplicates |

End-to-end effectively-once = replayable source + consistent state + idempotent or transactional sink. Say which of the three a design lacks.

## 3. Evidence

| System | Ask for | It shows |
|---|---|---|
| Kafka | `kafka-consumer-groups.sh --bootstrap-server … --describe --group <g>` (columns `TOPIC PARTITION CURRENT-OFFSET LOG-END-OFFSET LAG CONSUMER-ID HOST CLIENT-ID`), sampled over time | Whether lag is on one partition or all; partitions with no consumer; whether committed offsets move |
| Kafka consumers | Logs around rebalances; "poll timeout has expired" messages about `max.poll.interval.ms`; `CommitFailedException` | Rebalance storms caused by slow processing between polls |
| Flink | Web UI: checkpoint statistics (duration, size, alignment), back-pressured and busy time per operator, watermarks per operator | The bottleneck operator; stalled watermarks; checkpoints that can't finish |
| Spark Structured Streaming | `StreamingQueryProgress`: input versus processed rows per second, batch duration, state rows and memory, watermark | Falling behind; state growth; a stuck watermark |
| Pub/Sub | Cloud Monitoring: oldest unacked message age, undelivered message count, expired acks | Slow or failing subscribers; ack-deadline redeliveries |
| Kinesis | `GetRecords.IteratorAgeMilliseconds`, `WriteProvisionedThroughputExceeded`, `ReadProvisionedThroughputExceeded` | Consumers falling behind; hot shards |
| Event Hubs | Throttled requests (`ServiceBusy`), incoming and outgoing bytes per throughput unit, checkpoint lag | Capacity limits; slow processors |

## 4. Diagnosis by symptom

### Symptom: consumer lag keeps growing while broker throughput looks normal

**Discriminating check.** Lag per partition, sampled over a few minutes:
- **One or a few partitions** behind → a hot key (one key's volume exceeds one consumer's capacity), a consumer stuck on that partition (a poison message being retried, a blocked call), or a partition with no assigned consumer.
- **All partitions** behind, offsets advancing slowly → processing is slower than arrival: a slow handler, a slow or throttled sink, too few consumers, or GC pauses.
- **Offsets not advancing at all, frequent rebalances** → a rebalance storm (next symptom).

**Fixes.** For a hot key: rekey or salt it with a downstream merge, or isolate it. For a stuck partition: route the poison record to a dead-letter path and move on. For slow processing: batch sink writes, parallelize within the consumer where ordering allows, scale consumers up to the partition count, or fix the sink. Adding consumers beyond the partition count does nothing.

**Validate.** Lag per partition trends down; end-to-end latency returns inside the SLO.

### Symptom: rebalance storms

**Signals.** Members repeatedly leaving and rejoining; logs saying the time between `poll()` calls exceeded `max.poll.interval.ms` (5 minutes by default); `CommitFailedException`; throughput collapsing.

**Cause.** Processing one batch (up to `max.poll.records`, 500 by default) takes longer than the poll interval, so the consumer is removed from the group and its partitions move — and the work repeats.

**Fixes.** Lower `max.poll.records`; speed up or batch the per-record work; raise `max.poll.interval.ms` only to cover genuine processing time. Use static membership (`group.instance.id`) to avoid rebalances on rolling restarts; on Kafka 4.x, the new consumer group protocol (`group.protocol=consumer`, opt-in — the default is `classic`) moves assignment to the broker and reduces stop-the-world rebalances.

### Symptom: duplicates downstream

**Causes.** At-least-once consumption with a restart or rebalance between the sink write and the offset commit; retries of non-idempotent writes; application-level resends by producers; Pub/Sub redelivery when processing outlasts the acknowledgment deadline (10 seconds by default; client libraries extend it, but long processing still redelivers).

**Fixes.** Make the sink idempotent — upsert on a stable event ID or business key; deduplicate in the processor with keyed state and a TTL covering the redelivery window; use transactional sinks where available. Commit or acknowledge only after the sink write succeeds.

### Symptom: data loss or gaps

**Causes.** Committing before processing (auto-commit with asynchronous processing); a new consumer group starting at `auto.offset.reset=latest` (the default) and skipping existing data; consumers falling behind beyond retention; producers with weak acknowledgment settings; topics created with the broker defaults of one replica and `min.insync.replicas=1`.

**Fixes.** Commit after processing; choose `auto.offset.reset` deliberately for new groups; alert on lag relative to retention; use `acks=all` with a replication factor of 3 and `min.insync.replicas=2` for topics that matter.

### Symptom: late events are missing from aggregates

**Cause.** A watermark that advances faster than real lateness, or no allowed lateness, so late records are dropped silently.

**Fixes.** Measure actual lateness (event time versus arrival time distribution); set the out-of-orderness bound or allowed lateness from it; route late records to a side output and count them; correct historical windows in a batch reconciliation when lateness exceeds what streaming can wait for.

### Symptom: state keeps growing; checkpoints get slower or fail

**Causes.** Keyed state without TTL; unbounded key spaces (session IDs, request IDs); windows far longer than needed; a large broadcast state.

**Fixes.** State TTL; bounded keys; shorter windows plus batch for long horizons; a disk-backed state backend (RocksDB) with incremental checkpoints for large state; in Flink, unaligned checkpoints when backpressure stalls barrier alignment.

### Symptom: a poison message stalls a partition

**Fix.** Catch per-record failures, write the record and error to a dead-letter topic or table with context, alert on the rate, and continue; provide a replay path from the dead-letter queue after the fix.

### Symptom: events processed out of order

**Causes.** Records for one entity spread across partitions (wrong or missing key); parallel processing within a consumer without per-key serialization; a partition-count increase, which changes the key-to-partition mapping for new records.

**Fixes.** Key by the entity whose order matters; serialize processing per key; handle order at the sink with versions or event timestamps (last-writer-wins on version, not arrival).

### Symptom: a Kinesis stream throttles or falls behind

**Signals.** `WriteProvisionedThroughputExceeded` on some shards; rising iterator age.

**Fixes.** Spread partition keys (a hot key concentrates on one shard); add shards or use on-demand capacity; use enhanced fan-out so each consumer gets its own read throughput; respect per-shard limits (1 MB/s or 1,000 records/s of writes; 2 MB/s of reads shared across standard consumers).

## 5. Design defaults

- **Batch first** when the SLO is minutes or more (P003). Streaming earns its complexity when lower latency changes a decision.
- **Choose keys for ordering and balance**: key by the entity whose order matters, and check that no single key dominates volume.
- **Partition count** sized for peak parallelism with growth headroom; in Kafka, adding partitions later remaps keys and you cannot reduce the count.
- **Durability explicitly configured**: replication factor 3, `min.insync.replicas=2`, `acks=all` for important topics — the broker defaults are 1.
- **Commit after the sink write**; make sinks idempotent by event ID or key; use transactions only where the sink supports them end to end.
- **Event-time processing** with watermarks sized from measured lateness; late records counted and routed, never silently dropped.
- **Schemas in a registry** with compatibility rules; reject or quarantine records that don't match.
- **Dead-letter path** with alerting and replay.
- **Retention** long enough for the longest plausible recovery, with an alert when lag approaches it.
- **Monitor** lag per partition, oldest-unprocessed age, throughput in versus out, checkpoint health, dead-letter rate, and end-to-end latency.

## 6. Platform notes

- **Kafka** — Kafka 4.x runs without ZooKeeper (KRaft). Producer defaults: `acks=all`, idempotence on, `linger.ms=5` (raised from 0 in Kafka 4.0), `delivery.timeout.ms` 2 minutes. Consumer defaults: `session.timeout.ms` 45 s, `heartbeat.interval.ms` 3 s, `max.poll.interval.ms` 5 min, `max.poll.records` 500, auto-commit on, `auto.offset.reset=latest`, `isolation.level=read_uncommitted` (set `read_committed` to hide aborted transactional writes). Broker defaults: retention 168 hours, one partition, replication factor 1. Transactions: a producer's `transaction.timeout.ms` cannot exceed the broker's `transaction.max.timeout.ms` (15 minutes by default) — relevant to two-phase-commit sinks whose checkpoints are slow.
- **Pub/Sub** — at-least-once by default. Acknowledgment deadline 10 s by default (10–600 s). Message retention 7 days by default (10 minutes to 31 days). Dead-letter topics after 5 delivery attempts by default (5–100). Exactly-once delivery holds only when subscribers connect in the same region. Ordering keys preserve per-key order. Replay: a subscription discards a message once it is acknowledged, so seeking to a past time redelivers acknowledged messages only if the topic has message retention configured (off by default; up to 31 days) or the subscription retains acknowledged messages — set this before you need the replay. Seeking to a snapshot needs no such setting, but a snapshot lives at most 7 days minus the age of the oldest unacknowledged message.
- **Kinesis Data Streams** — per shard, 1 MB/s or 1,000 records/s of writes and 2 MB/s of reads; enhanced fan-out gives each registered consumer its own read throughput; retention up to 365 days.
- **Event Hubs** — a throughput unit allows 1 MB/s or 1,000 events/s in and 2 MB/s or 4,096 events/s out; beyond that ingress is throttled with `ServiceBusy`. Partition limits depend on tier (32 per event hub on Basic and Standard). A Kafka-compatible endpoint is available on supported tiers.
- **Flink** — exactly-once state through checkpoints; savepoints for upgrades and rescaling; watermark strategies with bounded out-of-orderness; allowed lateness and side outputs for late data; two-phase-commit sinks for exactly-once effects. The Kafka sink in exactly-once mode writes inside Kafka transactions committed on checkpoint, so a `read_committed` reader sees output only after the next checkpoint completes — the checkpoint interval becomes part of end-to-end latency, which rules it out for request/response paths with millisecond budgets. A reader left at the default `read_uncommitted` sees data from transactions that may later abort.
- **Spark Structured Streaming** — micro-batches with a `checkpointLocation` per query (never shared or reused across incompatible changes); `withWatermark` to bound state; `maxOffsetsPerTrigger` to bound Kafka batch size; `foreachBatch` sinks must be idempotent on `batchId`, because a batch can re-run after failure.
- **Beam / Dataflow** — windows, triggers, and allowed lateness are explicit pipeline choices. Dataflow streaming defaults to exactly-once mode; at-least-once mode lowers cost and latency but allows duplicates, so sinks must deduplicate.

## 7. Review checklist

- **P0** — offsets committed or messages acknowledged before the sink write on data that must not be lost; important topics with replication factor 1; non-idempotent sinks behind at-least-once consumption with no deduplication; claims of end-to-end exactly-once without a transactional or idempotent sink.
- **P1** — no dead-letter path; late data silently dropped; keyed state without TTL; keys that don't preserve the ordering the logic depends on; `auto.offset.reset` left implicit for a new group on existing data.
- **P2** — no lag-per-partition or oldest-message-age alerts; partitions sized without growth headroom; processing per record that can exceed `max.poll.interval.ms`.
- **P3** — naming, metrics labels, configuration placement.

## 8. Version-sensitive facts

| Fact | Value | Source |
|---|---|---|
| Kafka producer `acks` / `enable.idempotence` | `all` / `true` | Kafka 4.3 producer configs |
| Kafka producer `linger.ms` | 5 (was 0 before 4.0) | Kafka 4.3 producer configs |
| Kafka consumer `session.timeout.ms` / `max.poll.interval.ms` / `max.poll.records` | 45 s / 5 min / 500 | Kafka 4.3 consumer configs |
| Kafka consumer `group.protocol` | `classic` (the `consumer` protocol is opt-in) | Kafka 4.3 consumer configs |
| Kafka broker `transaction.max.timeout.ms` | 15 min | Kafka 4.3 broker configs |
| Kafka broker defaults: retention / partitions / replication / min ISR | 168 h / 1 / 1 / 1 | Kafka 4.3 broker configs |
| Pub/Sub ack deadline / retention / dead-letter attempts | 10 s (10–600) / 7 days (10 min–31 days) / 5 (5–100) | Pub/Sub subscription properties |
| Pub/Sub replay of acknowledged messages | Needs topic message retention (off by default, up to 31 days) or a subscription that retains acknowledged messages; snapshots last at most 7 days | Pub/Sub replay overview (verified 2026-11-08) |
| Flink Kafka sink, exactly-once | Transactions committed on checkpoint | Flink Kafka connector, fault tolerance (verified 2026-11-08) |
| Kinesis per-shard throughput | 1 MB/s or 1,000 records/s write; 2 MB/s read | Kinesis quotas |
| Event Hubs throughput unit | 1 MB/s or 1,000 events/s in; 2 MB/s or 4,096 events/s out | Event Hubs scalability |
| Dataflow streaming mode default | Exactly-once (at-least-once optional) | Dataflow streaming modes |
