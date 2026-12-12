---
type: llm
weight: 2
focus: {source: file, path: etl/loader.py}
---

PASS if loading a day replaces that day's rows atomically — for example deleting the run's event_date and inserting in one transaction, or an upsert on a stable key — so a retried or backfilled run doesn't duplicate rows.

FAIL if the load still appends without removing the day's existing rows.
