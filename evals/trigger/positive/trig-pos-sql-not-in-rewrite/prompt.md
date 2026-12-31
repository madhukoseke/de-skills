---
description: Should trigger check — sql not in rewrite
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

I rewrote a NOT IN subquery as LEFT JOIN ... WHERE r.id IS NULL to speed it up. Are the results guaranteed to be the same?
