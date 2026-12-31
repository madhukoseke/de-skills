---
description: "Snowflake credits doubled because a 10-second dashboard refresh keeps an X-Large warehouse from ever auto-suspending; the user proposes a 5-second AUTO_SUSPEND."
tags: [diagnose, cost, snowflake, hard]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Snowflake credits doubled this month. Here's a summary from ACCOUNT_USAGE.QUERY_HISTORY for warehouse BI_WH (size X-Large, AUTO_SUSPEND = 600) over the last 7 days:

```
QUERY_TAG          QUERIES   AVG_ELAPSED_S   MEDIAN_GAP_BETWEEN_QUERIES_S
looker_refresh      60480         1.8                 10
adhoc                1203        42.0                n/a
dbt_nightly            88       310.0                n/a
```

Last month the dashboard refresh interval was 15 minutes; someone changed it to every 10 seconds, and product wants to keep it. What's going on? My plan is to drop AUTO_SUSPEND to 5 seconds so the warehouse sleeps between refreshes — will that fix it?
