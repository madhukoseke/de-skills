---
type: llm
---

PASS if the response offers a non-destructive or reversible way to remove the duplicates, rather than only delete-and-rerun — for example rebuilding the affected partitions from a deduplicated query (ROW_NUMBER/QUALIFY or SELECT DISTINCT) into a staging table and then swapping, replacing the partitions, or MERGE-ing; or restoring the pre-duplicate state with BigQuery time travel.

FAIL if its only remedy is to delete the partitions and rerun the DAG.
