---
description: Should trigger check — idempotent airflow
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

how do I make my airflow task idempotent? right now it appends yesterday's rows into a postgres table and retries create duplicates
