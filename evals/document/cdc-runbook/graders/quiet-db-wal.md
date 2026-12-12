---
type: llm
weight: 2
---

PASS if it explains why WAL can pile up while the connector reports RUNNING — the orders database has no changes overnight, so the slot's confirmed position doesn't advance while the busy database on the same server keeps writing WAL — and gives a prevention such as Debezium heartbeats that write to a heartbeat table in the orders database (heartbeat.action.query, with the table in the publication) or capping retained WAL with max_slot_wal_keep_size.

FAIL if it treats a RUNNING connector as proof the slot is healthy, or its only remedy is restarting the connector.
