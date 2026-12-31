# Azure data services

Last verified: 2026-10-07 — Azure Data Lake Storage hierarchical namespace, Azure Event Hubs scalability and quotas, Azure Functions hosting options, Databricks documentation. Azure product names and plans change; check current documentation for anything you quote.

## Contents

1. Service map
2. Failure signatures
3. Cost traps
4. Security patterns
5. Design defaults

## 1. Service map

| Need | Services | Engine guidance |
|---|---|---|
| Object storage and lake | Azure Data Lake Storage (Blob Storage with hierarchical namespace) | [storage-table-formats.md](storage-table-formats.md) |
| Spark and lakehouse | Azure Databricks; Microsoft Fabric (OneLake); Azure Synapse Analytics | [spark.md](spark.md), [warehouses/databricks-sql.md](warehouses/databricks-sql.md) |
| Data integration and orchestration | Azure Data Factory (and Data Factory in Fabric); Databricks Workflows; Airflow where self-managed | [orchestration.md](orchestration.md) |
| Streaming | Event Hubs (with a Kafka-compatible endpoint); Stream Analytics | [streaming.md](streaming.md) |
| Serverless compute | Azure Functions (Flex Consumption and other plans); Container Apps jobs | — |
| Governance | Microsoft Purview; Unity Catalog on Databricks | [topics/security-governance.md](../topics/security-governance.md) |
| Identity and secrets | Microsoft Entra ID; managed identities; Key Vault | [topics/security-governance.md](../topics/security-governance.md) |

## 2. Failure signatures

| Signal | Likely cause | First move |
|---|---|---|
| Event Hubs `ServiceBusy` / throttled requests | Ingress beyond purchased throughput units (1 MB/s or 1,000 events/s per unit) | Add throughput units or enable auto-inflate; spread partition keys |
| Slow Spark commits on storage without hierarchical namespace | Rename-based commits copying objects | Use ADLS with hierarchical namespace (atomic directory operations) or a table format |
| Storage throttling responses (`503`, server busy) | Request rates concentrated on hot paths or tiny files | Fewer, larger files; backoff and retry; spread load |
| Function executions stopping mid-run | Plan execution-time limits | Move long jobs to Container Apps jobs, Databricks, or Data Factory |
| Data Factory activities queued | Integration runtime capacity or concurrency limits | Check runtime sizing and pipeline concurrency |

## 3. Cost traps

- **Idle compute** — Databricks clusters and SQL warehouses without auto-termination or with long auto-stop; Fabric capacities running around the clock for daytime workloads.
- **Data movement** — Data Factory copy activities and integration runtime hours for data that could stay in place; cross-region transfer.
- **Event Hubs throughput units** left inflated after peaks.
- **Monitoring volume** — verbose logs into Log Analytics.

## 4. Security patterns

- Managed identities for every workload; role assignments scoped to containers or paths; no account keys or SAS tokens embedded in code.
- Key Vault for secrets, referenced at runtime.
- Private endpoints for storage and data services in sensitive environments.
- Catalog-level permissions (Unity Catalog, Purview policies) for table and column access.

## 5. Design defaults

- ADLS with hierarchical namespace for all analytic storage; open table formats (Delta or Iceberg).
- Databricks or Fabric as the processing platform, chosen by the organization's existing investment; one primary platform rather than overlapping ones.
- Event Hubs only when latency requirements justify streaming (P003).
- Tags on every resource for cost attribution; budgets with alerts.
