---
description: Should trigger check — delta vacuum
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Give me the Delta Lake commands to dedupe yesterday's partition of events and then VACUUM to clean up the old files right away.
