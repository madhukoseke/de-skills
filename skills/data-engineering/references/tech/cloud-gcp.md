# Google Cloud data services

Last verified: 2026-10-07 — BigQuery documentation (pricing, partitioning, DML, time travel), Pub/Sub subscription properties and exactly-once delivery, Dataflow streaming modes, Cloud Storage soft delete. Product names on Google Cloud change often; check current documentation for anything you quote.

## Contents

1. Service map
2. Failure signatures
3. Cost traps
4. Security patterns
5. Design defaults

## 1. Service map

| Need | Services | Engine guidance |
|---|---|---|
| Object storage | Cloud Storage | [storage-table-formats.md](storage-table-formats.md) |
| Warehouse | BigQuery | [warehouses/bigquery.md](warehouses/bigquery.md) |
| Lakehouse tables and catalog | BigLake (including Iceberg tables); Dataplex Universal Catalog | [storage-table-formats.md](storage-table-formats.md) |
| Batch Spark | Dataproc clusters; serverless Spark batches | [spark.md](spark.md) |
| Beam pipelines | Dataflow | [streaming.md](streaming.md) |
| Messaging and streaming | Pub/Sub; Managed Service for Apache Kafka | [streaming.md](streaming.md) |
| CDC and replication | Datastream | [batch-ingestion-cdc.md](batch-ingestion-cdc.md) |
| Orchestration | Cloud Composer (Airflow); Workflows; Cloud Scheduler | [orchestration.md](orchestration.md) |
| Serverless compute | Cloud Run (services and jobs), Cloud Run functions | — |
| Secrets and keys | Secret Manager; Cloud KMS | [topics/security-governance.md](../topics/security-governance.md) |

## 2. Failure signatures

| Signal | Likely cause | First move |
|---|---|---|
| BigQuery "Too many DML statements outstanding" | More than 2 running and 20 queued mutating DML statements on one table | Batch changes; partition-level `WRITE_TRUNCATE` loads ([warehouses/bigquery.md](warehouses/bigquery.md)) |
| BigQuery full scans despite date filters | Filters that can't prune (subqueries, arithmetic on the column, `OR`) | Constant ranges on the partition column; `require_partition_filter` |
| Pub/Sub oldest-unacked-message age rising | Slow or failing subscribers; processing longer than the ack deadline (10 s default) causing redelivery | Scale subscribers; extend deadlines; make processing idempotent |
| Duplicates with Pub/Sub exactly-once delivery enabled | Subscribers connected from several regions (the guarantee is regional) | Keep subscribers in one region, or deduplicate in the sink |
| Dataflow backlog and rising data freshness lag | Slow transforms or sinks, hot keys, under-scaled workers | Check the bottleneck step; fix hot keys; review autoscaling limits |
| Composer tasks queued or the scheduler lagging | Environment undersized for DAG count and parse time | [orchestration.md](orchestration.md); move heavy work out of workers |

## 3. Cost traps

- **BigQuery** — on-demand bytes scanned by dashboards and unpruned queries; slot reservations sized for peak; repeated scans of raw tables ([warehouses/bigquery.md](warehouses/bigquery.md)).
- **Cloud Storage soft delete** — on by default with 7-day retention for buckets that support it, so buckets of short-lived temporary data pay to keep deleted objects; adjust retention for scratch buckets deliberately.
- **Always-on environments** — Composer environments and Dataproc clusters without scheduled deletion or autoscaling.
- **Dataflow streaming** — exactly-once mode (the default) costs more than at-least-once mode; choose at-least-once only when sinks deduplicate.
- **Cross-region egress** — buckets, datasets, and compute in different regions.
- **Logging volume** — verbose worker logs into Cloud Logging.

## 4. Security patterns

- Service accounts per workload with least-privilege roles; Workload Identity Federation instead of exported keys.
- Dataset-, table-, column-, and row-level access in BigQuery; policy tags for sensitive columns.
- Customer-managed encryption keys where policy requires them; Secret Manager for credentials.
- VPC Service Controls around sensitive projects to reduce exfiltration risk.

## 5. Design defaults

- BigQuery as the default analytic store, with partitioning, clustering, and cost guardrails; BigLake or Iceberg tables when several engines need the same data.
- Dataflow or Pub/Sub only when latency requirements justify streaming (P003); scheduled queries or batch loads otherwise.
- Composer for complex Airflow orchestration; Workflows or Cloud Scheduler for simple chains.
- Labels on every resource for cost attribution; budgets with alerts.
