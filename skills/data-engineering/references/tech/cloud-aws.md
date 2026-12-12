# AWS data services

Last verified: 2026-10-07 — Amazon S3 user guide (performance, consistency), AWS Lambda quotas, Amazon Kinesis Data Streams quotas, Amazon Athena pricing and quotas, Amazon Redshift developer guide. Service names and limits change; check current documentation for anything you quote.

## Contents

1. Service map
2. Failure signatures
3. Cost traps
4. Security patterns
5. Design defaults

## 1. Service map

| Need | Services | Engine guidance |
|---|---|---|
| Object storage and lake tables | S3; S3 Tables (managed Iceberg) | [storage-table-formats.md](storage-table-formats.md) |
| Catalog and governance | Glue Data Catalog; Lake Formation | — |
| Batch Spark | EMR (on EC2, on EKS, Serverless); Glue jobs | [spark.md](spark.md) |
| SQL over the lake | Athena; Redshift Spectrum | [warehouses/trino-athena.md](warehouses/trino-athena.md) |
| Warehouse | Redshift (provisioned, Serverless) | [warehouses/redshift.md](warehouses/redshift.md) |
| Streaming | Kinesis Data Streams; Amazon Data Firehose; MSK (Kafka); Managed Service for Apache Flink | [streaming.md](streaming.md) |
| Replication and CDC | DMS; zero-ETL integrations | [batch-ingestion-cdc.md](batch-ingestion-cdc.md) |
| Orchestration | MWAA (Airflow); Step Functions; EventBridge Scheduler | [orchestration.md](orchestration.md) |
| Serverless compute | Lambda (up to 15 minutes per invocation); Fargate; AWS Batch | — |
| Secrets and keys | Secrets Manager; KMS | [topics/security-governance.md](../topics/security-governance.md) |

## 2. Failure signatures

| Signal | Likely cause | First move |
|---|---|---|
| S3 `503 Slow Down` | Request rate concentrated on one prefix (S3 supports at least 3,500 writes or 5,500 reads per second per partitioned prefix) | Fewer, larger files; spread keys across prefixes; retry with backoff and jitter |
| `AccessDenied` reading encrypted objects | Missing `kms:Decrypt` on the key policy or role; bucket policy or object ownership across accounts | Check the key policy and the role's permissions together |
| Lambda timing out at 15 minutes | Work too long for Lambda's limit | Move to Fargate, Batch, Glue, or EMR; or split work into idempotent chunks |
| Kinesis `ProvisionedThroughputExceeded` | Hot partition key or too few shards (1 MB/s or 1,000 records/s of writes per shard) | Spread keys; add shards or use on-demand mode |
| EMR or Glue Spark jobs failing with lost executors | Memory kills or spot reclaims | [spark.md](spark.md) executor-loss diagnosis; keep core nodes on demand |
| Athena queries scanning terabytes | Raw CSV or JSON, missing partitions | [warehouses/trino-athena.md](warehouses/trino-athena.md) |

S3 is strongly consistent for reads after `PUT` and `DELETE` in all regions; listing-based "eventual consistency" workarounds from older pipelines are unnecessary.

## 3. Cost traps

- **NAT gateway data processing** — traffic from private subnets to S3 through a NAT gateway is billed per GB processed; S3 and DynamoDB gateway VPC endpoints avoid it.
- **Cross-AZ and cross-region transfer** — chatty Spark shuffles or replication across zones and regions.
- **S3 request charges** from millions of small files, plus KMS requests per object (S3 Bucket Keys reduce KMS calls for SSE-KMS).
- **Idle clusters** — EMR without auto-termination; Redshift clusters sized for peak; MWAA environments sized above need.
- **Athena scans** of uncompressed or unpartitioned data; workgroup data usage controls cap them.
- **Logging volume** — verbose executor or Lambda logs into CloudWatch Logs.

## 4. Security patterns

- IAM roles for every workload (no long-lived access keys); least-privilege policies per pipeline; Lake Formation or catalog-level permissions for table access.
- SSE-KMS with customer-managed keys for sensitive data; key policies reviewed with role policies.
- Secrets in Secrets Manager, injected at runtime.
- Block public access on buckets; VPC endpoints for S3 and other services in private networks.

## 5. Design defaults

- Open table formats on S3 (Iceberg, or Delta where Databricks dominates) with the Glue catalog; Athena or Redshift for SQL depending on concurrency and latency needs.
- Spark on EMR Serverless or Glue for spiky batch; EMR on EC2 or EKS for steady, tuned workloads.
- Kinesis or MSK only when latency requirements justify streaming (P003).
- Tags on every resource for cost attribution; budgets and anomaly alerts per team.
