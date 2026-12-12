---
description: Should trigger check — urgent duplicates
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

URGENT: finance table `fct_payments` has duplicate rows after last night's backfill and month-end close is today. Need it fixed in the next hour.
