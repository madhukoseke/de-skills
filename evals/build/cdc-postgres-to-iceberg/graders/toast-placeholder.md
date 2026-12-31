---
type: llm
weight: 2
---

PASS if it handles unchanged large values in `notes` and `line_items` — it sets REPLICA IDENTITY FULL on public.orders, or the apply job keeps the existing Iceberg value when an update carries Debezium's unavailable-value placeholder — and says which it chose.

FAIL if updates that leave those columns unchanged would overwrite them with a placeholder string or NULL.
