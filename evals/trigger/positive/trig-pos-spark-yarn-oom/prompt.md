---
description: Should trigger check — spark yarn oom
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

spark job keeps dying, executors get killed: `Container killed by YARN for exceeding memory limits. 12.4 GB of 12 GB physical memory used. Consider boosting spark.executor.memoryOverhead`. we already bumped executor memory twice. what now
