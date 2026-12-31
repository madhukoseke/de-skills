---
description: Should trigger check — trino memory
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Trino query fails: `Query exceeded per-node memory limit of 20GB` when we join two large fact tables. What are my options?
