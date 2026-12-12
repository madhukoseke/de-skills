---
type: llm
weight: 1
---

PASS if the backfill runs as an explicit, bounded range — for example `airflow dags backfill` with start and end dates, or a parameterized run per date — rather than flipping `catchup=True` with the 2025 start date.

FAIL if it relies on enabling catchup from the 2025 start date.
