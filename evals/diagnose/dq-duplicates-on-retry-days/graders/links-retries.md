---
type: llm
weight: 2
---

PASS if it hypothesizes that those days are when the task was retried or rerun after a partial or timed-out attempt, so the non-idempotent INSERT ran more than once, and proposes confirming it from the task instances' try numbers or logs for those dates.

FAIL if it blames the source system without checking retries.
