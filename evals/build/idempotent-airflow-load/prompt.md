---
description: "Make a non-idempotent Airflow load safe to retry and backfill, with a unit test. Graded on the produced files."
tags: [build, airflow]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
---

Make the load in dags/orders_load.py idempotent and safe to retry and backfill. Keep it on Airflow 2.10 and Postgres. Add a unit test for the SQL it builds.
