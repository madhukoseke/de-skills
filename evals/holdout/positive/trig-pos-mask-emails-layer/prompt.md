---
description: Should trigger check — mask emails layer
tags: [holdout, positive]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Where should we mask emails, in the raw layer or the marts? Analysts only need the domain.
