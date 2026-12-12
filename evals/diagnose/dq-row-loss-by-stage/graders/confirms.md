---
type: llm
weight: 1
---

PASS if it gives a confirming check before the fix — for example an anti-join counting int_orders_dedup rows with no matching dim_customer row, expected to be about 37.5k.

FAIL if it gives no confirming check.
