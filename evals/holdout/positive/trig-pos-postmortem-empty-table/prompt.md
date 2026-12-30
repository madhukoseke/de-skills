---
description: Should trigger check — postmortem empty table
tags: [holdout, positive]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Write the postmortem: yesterday's revenue table was empty from 06:00 to 09:40 because the extract ran before the source export finished.
