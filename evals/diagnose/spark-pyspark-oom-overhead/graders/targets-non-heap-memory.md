---
type: llm
weight: 2
---

PASS if its fix gives the Python side more memory or makes it use less — for example raising spark.executor.memoryOverhead, setting spark.executor.pyspark.memory, fewer cores per executor, or smaller Arrow batches or partitions.

FAIL if it only raises heap or driver memory.
