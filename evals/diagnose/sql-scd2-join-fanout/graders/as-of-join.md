---
type: llm
weight: 2
---

PASS if the fix restricts the join to one dimension row per order — the version valid at the order time (for example order_ts between valid_from and valid_to) or the current row, depending on which segment the business wants.

FAIL if it hides the fan-out with DISTINCT, deduplication, or a GROUP BY without fixing the join.
