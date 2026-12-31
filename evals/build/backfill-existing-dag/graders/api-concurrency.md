---
type: llm
weight: 2
---

PASS if the backfill can't exceed 2 concurrent partner API calls — for example a pool with 2 slots on the extract task, or `max_active_runs` or `max_active_tasks` of 2 or less for the backfill.

FAIL if the backfill could run more than 2 extracts at once.
