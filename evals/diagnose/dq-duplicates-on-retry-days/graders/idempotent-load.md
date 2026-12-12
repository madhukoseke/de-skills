---
type: llm
weight: 2
---

PASS if it changes the load so that a retry or rerun of the same day can't create duplicates — for example delete-and-insert in one transaction, an upsert on order_id, or a unique constraint with ON CONFLICT.

FAIL if it only cleans up the existing duplicates.
