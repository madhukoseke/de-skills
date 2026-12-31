---
description: Should trigger check — missing days average
tags: [holdout, positive]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Some days have no rows in daily_sales, so the weekly average comes out too high. How do I fix the query?
