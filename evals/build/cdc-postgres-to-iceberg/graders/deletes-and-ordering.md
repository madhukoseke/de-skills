---
type: llm
weight: 2
focus: {source: file, path: jobs/apply_orders_cdc.py}
---

PASS if the apply job handles inserts, updates, and deletes, and keeps only the latest change per key within a batch (by LSN or source timestamp), so applying the same batch twice gives the same table.

FAIL if it ignores deletes or the ordering of several changes to one key within a batch.
