---
description: Should trigger check — bq scan cost
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

BigQuery is scanning ~40 TB a day for a dashboard query even though we filter on event_date. The table is partitioned on event_ts. Why isn't pruning working?
