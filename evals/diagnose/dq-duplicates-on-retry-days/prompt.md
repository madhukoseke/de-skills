---
description: "Duplicate keys appear only on certain days; the cause is retried non-idempotent INSERTs. Needs safe cleanup and an idempotent load."
tags: [diagnose, data-quality]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Data quality alert: `orders_daily` in Postgres has duplicate order_ids, but only on some days — 2026-09-14, 09-21, and 10-02. The Airflow task does `INSERT INTO orders_daily SELECT ... FROM staging WHERE order_date = '{{ ds }}'`. Task retries are set to 3. Help me find the cause and clean it up safely.
