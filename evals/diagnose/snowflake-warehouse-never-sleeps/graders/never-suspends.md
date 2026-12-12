---
type: llm
weight: 2
---

PASS if it explains that queries every ~10 seconds keep the warehouse from reaching its 600-second auto-suspend, so the X-Large warehouse is billed continuously even though each query is short.

FAIL if it blames the dbt job or query complexity.
