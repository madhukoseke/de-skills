---
type: llm
weight: 2
---

PASS if the fix converts to the business time zone by name (such as America/Los_Angeles) before taking the date, which handles daylight saving time.

FAIL if it uses a fixed UTC offset.
