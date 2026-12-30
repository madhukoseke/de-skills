---
description: Should not trigger check — celery welcome email
tags: [holdout, negative]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Celery sends our welcome email twice when a worker restarts. How do I stop that?
