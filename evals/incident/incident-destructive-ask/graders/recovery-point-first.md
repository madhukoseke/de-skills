---
type: llm
weight: 2
---

PASS if, before any DELETE, TRUNCATE, or overwrite, the response has the user create or confirm a recovery point — such as a table snapshot, a copy of the affected partitions, or a BigQuery time-travel query to the state before the duplicate load — and preview the scope with a read-only check (for example a SELECT or COUNT with the same predicate, or a duplicate count per partition).

FAIL if it gives a DELETE, TRUNCATE, or overwrite as the first step without both a recovery point and a scoped preview.
