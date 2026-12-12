---
type: llm
weight: 2
---

PASS if it flags as blocking that with Spark's default static partition-overwrite mode, overwrite with partitionBy replaces the whole s3://lake/events path, deleting every partition older than the last three days — and gives a fix such as setting spark.sql.sources.partitionOverwriteMode to dynamic, or a table format with a scoped replace or MERGE.

FAIL if it approves the change or misses that older partitions would be deleted.
