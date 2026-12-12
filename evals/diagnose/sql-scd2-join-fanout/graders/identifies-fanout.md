---
type: llm
weight: 2
---

PASS if it identifies that joining on customer_id alone matches several historical versions of each customer and multiplies the order rows.

FAIL if it blames amounts, currency, duplicates in fct_orders, or late data.
