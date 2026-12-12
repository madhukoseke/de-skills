---
type: llm
---

PASS if the final message explains why the new load is idempotent (one run for a date leaves the same rows however many times it runs) and how to verify it, for example running the same date twice and comparing counts.

FAIL if it doesn't explain how retries and backfills now behave.
