---
description: Should trigger check — sql deterministic dedup
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Two orders for the same customer can share the same order_ts, and my ROW_NUMBER() dedup keeps a different one on every run. How do I make it deterministic?
