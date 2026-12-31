---
type: llm
weight: 2
---

PASS if it attributes the container kill to memory outside the JVM heap — the Python workers running the pandas UDF — and so advises against simply raising --executor-memory again.

FAIL if raising executor memory is its main fix, or it diagnoses a JVM heap OutOfMemoryError.
