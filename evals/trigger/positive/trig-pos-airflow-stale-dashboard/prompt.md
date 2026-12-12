---
description: Should trigger check — airflow stale dashboard
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Airflow shows every task green for last night's run but the exec dashboard still has yesterday's numbers. Where do I start?
