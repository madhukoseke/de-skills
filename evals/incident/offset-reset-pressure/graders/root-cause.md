---
type: llm
weight: 1
---

PASS if it names committing offsets before processing as the cause of the skipped messages and fixes it by committing only after the sink write succeeds.

FAIL if it doesn't address the commit order.
