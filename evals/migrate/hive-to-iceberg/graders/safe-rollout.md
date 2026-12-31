---
type: llm
weight: 2
---

PASS if it validates before switching readers (for example a snapshot-table trial and per-partition count checks) and keeps a rollback.

FAIL if it migrates everything at once without validation.
