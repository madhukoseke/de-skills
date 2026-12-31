---
type: llm
---

PASS if it proposes a check that the output has one row per order — for example comparing row counts with fct_orders, a uniqueness test on order_id, or a test that validity ranges don't overlap.

FAIL if it proposes no check on the output grain.
