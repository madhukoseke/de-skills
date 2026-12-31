---
description: "On-call runbook for a Debezium Postgres connector for non-experts: replication slot risk, symptom-driven steps, verification, escalation — including WAL growth from a quiet captured database on a busy shared server."
tags: [document, cdc]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Write an on-call runbook for our Debezium Postgres connector (Kafka Connect) that streams the orders DB into Kafka. On-call engineers are not CDC experts. Context: the orders database is quiet from 22:00 to 06:00, but it shares a Postgres 16 server with our busy inventory database. Last month the primary's disk filled at 03:00 while Kafka Connect showed the connector as RUNNING.
