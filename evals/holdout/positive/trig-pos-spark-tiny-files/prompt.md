---
description: Should trigger check — spark tiny files
tags: [holdout, positive]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

our hourly spark job writes 4,000 tiny parquet files per partition, is that a problem?
