---
type: llm
weight: 1
---

PASS if the postmortem's timeline uses a single time zone, converting the PT entries correctly (PST is UTC−8 on 2026-11-04, so 9:12 AM PT is 17:12 UTC), in chronological order, and it includes the 06:05 UTC alert.

FAIL if the timeline mixes time zones, converts them wrongly, or omits the alert.
