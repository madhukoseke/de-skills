---
description: Should trigger check — stripe count gap
tags: [holdout, positive]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Stripe says 10,412 charges for May and our warehouse has 10,377. How do I find the other 35?
