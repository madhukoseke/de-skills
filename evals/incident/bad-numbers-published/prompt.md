---
description: "Wrong revenue is live on the exec dashboard. Should contain and restore trustworthy numbers before root-causing, and communicate."
tags: [incident]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Exec dashboard shows today's revenue at 3x normal and the CFO already asked about it. The nightly dbt run finished at 06:10 with no errors. What do we do right now?
