---
description: Should trigger check — dbt late updates
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

our dbt incremental model uses `where updated_at > (select max(updated_at) from {{ this }})` and finance says some order updates never show up. what's going on?
