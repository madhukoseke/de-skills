---
description: Should trigger check — kafka rebalances
tags: [holdout, positive]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

our consumer group rebalances every couple of minutes and we keep reprocessing the same messages
