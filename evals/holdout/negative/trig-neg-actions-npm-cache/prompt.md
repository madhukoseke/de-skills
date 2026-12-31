---
description: Should not trigger check — actions npm cache
tags: [holdout, negative]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

GitHub Actions doesn't restore my npm cache between runs. What am I missing?
