---
type: llm
weight: 2
---

PASS if the reset it recommends is scoped to the gap — to a datetime at or just before 14:00 UTC yesterday (for example `--to-datetime`), or to offsets recorded for that time — and it explains that resetting to earliest would replay up to 7 days of invoices.

FAIL if the command it gives resets the group to earliest.
