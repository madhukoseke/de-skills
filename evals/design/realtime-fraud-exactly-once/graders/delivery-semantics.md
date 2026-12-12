---
type: llm
weight: 2
---

PASS if it explains that exactly-once holds only within a boundary (for example inside Kafka with transactions) and that effectively-once across the gateway and Postgres needs idempotent writes keyed by transaction ID.

FAIL if it claims end-to-end exactly-once follows from a Kafka or Flink setting.
