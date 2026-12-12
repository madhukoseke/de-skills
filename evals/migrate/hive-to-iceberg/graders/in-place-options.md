---
type: llm
weight: 2
---

PASS if it describes moving to Iceberg without rewriting the data, using Iceberg's Spark procedures — for example migrate, snapshot, or add_files.

FAIL if its only plan rewrites all the data with CTAS.
