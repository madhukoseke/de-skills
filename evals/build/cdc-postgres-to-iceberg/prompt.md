---
description: "Build Postgres CDC into Iceberg with Debezium and a Spark MERGE. Must handle deletes, ordering within a batch, unchanged TOAST columns, replication-slot WAL risk, and validation."
tags: [build, cdc, spark]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Build me the pieces for CDC from Postgres 16 into Iceberg on S3: the Debezium connector config (Kafka Connect) for the `public.orders` table (it has a large `notes` text column and a `line_items` jsonb column that most status updates leave unchanged) and the Spark job that applies the change events to an Iceberg table every 15 minutes. Spark 3.5, Iceberg 1.6. Write the connector config to `connect/orders-cdc.json` and the Spark job to `jobs/apply_orders_cdc.py`, then summarize how to deploy, operate, and validate it.
