---
description: Should trigger check — dbt unique key
tags: [holdout, positive]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

should i set unique_key on this incremental model? it only has event_id and loaded_at, and we rerun the last 3 days every night
