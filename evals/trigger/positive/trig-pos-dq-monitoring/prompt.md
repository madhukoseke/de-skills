---
description: Should trigger check — dq monitoring
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Our orders feed sometimes arrives with 30% null customer_ids and nothing alerts. What checks and monitoring should we put on it?
