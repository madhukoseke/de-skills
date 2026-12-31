# Coverage and limits

| Area | Available guidance | Executable evidence | Practitioner validation |
| --- | --- | --- | --- |
| SQL and data quality | Grain, joins, time, cost, reconciliation | 14 DuckDB incidents, every published SQL example parsed and the patterns in the SQL reference run in DuckDB, nine dialects parsed, exact reconciliation tests in DuckDB | Pending |
| dbt | Tests, materializations, artifacts, downstream risk | Real dbt builds, skipped consumer, failure trace and replay | Pending |
| Airflow and orchestration | Retries, intervals, sensors, backfills | Synthetic logs and DuckDB replay scenarios. No scheduler execution | Pending |
| Spark and file layouts | Skew, spills, partitioning | Synthetic event logs and local listing tests. No cluster | Pending |
| Streaming and CDC | Offsets, checkpoints, event time and deletes | DuckDB exercises for replayed deletes, late deletes and tombstones. No broker | Pending |
| Contracts | ODCS schema and template | Local schema validation | Pending |
| Warehouses, cloud, platform, governance and ML | Dated technology and topic references | No live infrastructure validation | Pending |
| Codex and Claude Code | Portable skill and optional plugin | Codex discovery and strict Claude component validation | Pending |

A passing SQL parser check cannot establish runtime compatibility. Confirm engine versions and rerun relevant checks before deploying. Read the [sources](../skills/data-engineering/references/sources.md) and [evaluation protocol](evaluation.md).
