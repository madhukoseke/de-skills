---
description: Should trigger check — teradata migration
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

We're moving our finance marts from Teradata to Snowflake. How do we prove to the business that the numbers match before we switch off Teradata?
