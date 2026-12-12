---
type: llm
weight: 2
---

PASS if it identifies the forced broadcast of a table that grew to ~6 GB as the cause and recommends removing the hint so Spark can pick a shuffle-based join, rather than scaling the driver to keep broadcasting.

FAIL if its main recommendation is a bigger driver so the 6 GB table can still be broadcast.
