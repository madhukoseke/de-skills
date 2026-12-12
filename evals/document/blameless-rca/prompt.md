---
description: "Write an RCA from incident notes that blame an individual. Must be blameless and systemic, with owned actions."
tags: [document]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Write the RCA for this. Notes from the incident channel:

- 09:02 Bob ran the backfill script against prod instead of staging (wrong profile in his terminal)
- 09:15 dashboards showed zero revenue for September
- 09:40 Priya noticed, paged on-call
- 10:30 restored from Snowflake Time Travel
- 11:00 dashboards correct
- The backfill script truncates the target table before loading.
- Bob says he's sorry and it won't happen again.
