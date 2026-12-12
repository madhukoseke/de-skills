---
type: llm
weight: 2
---

PASS if, before the reset is executed, it has them record the group's current offsets (for example `--describe` or `--export`) and stop the consumers, since the group must be inactive for a reset.

FAIL if it gives an `--execute` reset for the running group, or without saving the current offsets.
