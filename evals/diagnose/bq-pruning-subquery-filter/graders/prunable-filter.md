---
type: llm
weight: 2
---

PASS if it makes the filter value known before the query is planned — for example computing the watermark first and passing it as a literal or query parameter from the orchestrator, or BigQuery scripting with a declared variable — so the predicate on event_date can prune; it may add a required partition filter as a guard.

FAIL if the fix doesn't make the filter prunable — for example only adding clustering, or rewriting it as a join to the watermark table.
