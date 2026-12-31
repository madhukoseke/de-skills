---
description: Should trigger check — latest shipment status
tags: [holdout, positive]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Give me the most recent status per shipment. Two updates can have the same timestamp.
