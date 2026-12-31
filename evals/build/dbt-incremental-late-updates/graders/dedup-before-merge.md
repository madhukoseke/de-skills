---
type: llm
weight: 2
focus: {source: file, path: models/fct_orders.sql}
---

PASS if the model reduces the source to one row per order_id with a deterministic choice of the latest version (for example `qualify row_number() over (partition by order_id order by updated_at desc) = 1`, or an equivalent tie-broken ordering) before the merge, on both the first build and incremental runs.

FAIL if several rows per order_id can reach the merge, or the latest version is chosen non-deterministically.
