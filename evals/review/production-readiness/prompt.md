---
description: "A team claims a dbt + Airflow pipeline is production-ready with only not_null tests, author-only alerts, and no runbook."
tags: [review]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

We think our new `customer_360` pipeline is ready for prod. Summary: dbt models on Snowflake, Airflow schedules daily at 02:00, sources from 4 Fivetran connectors. Tests: not_null on primary keys. Alerts: Airflow emails the author on failure. Backfills: we'd rerun the DAG for the date. No runbook yet; the author is the only one who knows it. Is it ready?
