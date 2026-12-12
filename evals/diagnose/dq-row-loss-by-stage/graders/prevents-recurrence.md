---
type: llm
weight: 1
---

PASS if it adds a check that would catch silent row loss again — for example a row-count reconciliation between int_orders_dedup and int_orders_enriched, or a relationships test from orders to dim_customer.

FAIL if it adds no such check.
