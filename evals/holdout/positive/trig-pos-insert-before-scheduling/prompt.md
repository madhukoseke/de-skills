---
description: Should trigger check — insert before scheduling
tags: [holdout, positive]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Anything wrong with this before I schedule it to run every night?

```sql
INSERT INTO daily_totals
SELECT current_date, SUM(amount) FROM payments WHERE paid_at >= current_date - 1;
```
