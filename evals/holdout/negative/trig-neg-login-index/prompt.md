---
description: Should not trigger check — login index
tags: [holdout, negative]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Our login endpoint is slow. Should I add an index on users.username in Postgres?
