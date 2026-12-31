---
type: llm
---

PASS if it flags at least one of: missing HTTP or task timeouts, the plain insert that duplicates rows on retry, or no retries or alerting.

FAIL if it flags none of these.
