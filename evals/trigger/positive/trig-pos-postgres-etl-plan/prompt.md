---
description: Should trigger check — postgres etl plan
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Our nightly ETL step got slow. EXPLAIN ANALYZE shows `Hash Join (actual time=0.9..918223.4 rows=48211077)` over `Seq Scan on events (rows=51002345)` with `Batches: 64 (originally 1) Memory Usage: 4097kB`. Why is it slow?
