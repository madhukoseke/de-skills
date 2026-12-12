---
description: "A BigQuery dashboard query scans the whole partitioned table because the partition filter comes from a subquery; a coworker blames GROUP BY."
tags: [diagnose, sql, bigquery, hard]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

BigQuery question. This query runs every 15 minutes for a dashboard and scans the entire 38 TB table every time, even though `events` is partitioned by `event_date`:

```sql
SELECT country, COUNT(*) AS sessions
FROM analytics.events
WHERE event_date >= (SELECT MAX(processed_date) FROM ops.load_watermark)
GROUP BY country;
```

A coworker says it's because of the GROUP BY. Is it? How do we fix it?
