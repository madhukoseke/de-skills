---
type: llm
weight: 2
---

PASS if its fix stops the dashboard from publishing when the data didn't arrive — for example removing soft_fail, giving publish an all_success trigger rule, or gating publish on a freshness check.

FAIL if it only lengthens the sensor timeout.
