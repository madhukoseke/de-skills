---
description: "A 12-person startup with 5 GB/day is offered Kafka + Flink + Iceberg + Trino on Kubernetes. Should right-size and give growth triggers."
tags: [design]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

We're a 12-person startup. ~5 GB/day of app events and Postgres data, 3 analysts, dashboards refreshed hourly is fine. Our new data hire proposes Kafka + Flink + Iceberg on S3 + Trino on Kubernetes. Is that the right architecture for us? What would you build?
