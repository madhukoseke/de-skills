---
description: Should trigger check — dbt snapshot deletes
tags: [holdout, positive]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Rows deleted in the app still show as current in our dbt snapshot. Is that expected?
