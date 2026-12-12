---
type: llm
weight: 2
---

PASS if it flags that the task uses wall-clock time instead of the run's logical date or data interval, so reruns and backfills load the wrong day.

FAIL if it misses the wall-clock date.
