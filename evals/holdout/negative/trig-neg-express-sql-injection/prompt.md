---
description: Should not trigger check — express sql injection
tags: [holdout, negative]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Is this Express route open to SQL injection? `db.query('SELECT * FROM users WHERE id = ' + req.params.id)`
