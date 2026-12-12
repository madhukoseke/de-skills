---
type: llm
weight: 2
---

PASS if it explains that taking DATE() of a UTC timestamp assigns orders placed in the evening Pacific time (after midnight UTC) to the next business day, so totals shift between adjacent days.

FAIL if it blames late data or rounding.
