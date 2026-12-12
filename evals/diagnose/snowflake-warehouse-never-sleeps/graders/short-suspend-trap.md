---
type: llm
weight: 2
---

PASS if it explains that dropping AUTO_SUSPEND to 5 seconds won't fix 10-second polling — for example because suspension is checked only about every 30 seconds so the warehouse still never sleeps, or because each resume bills a 60-second minimum so suspending between polls would cost more — and points to reducing the polling, serving it from the result cache or a pre-aggregated table, or a small dedicated warehouse instead.

FAIL if it endorses the 5-second AUTO_SUSPEND as the fix.
