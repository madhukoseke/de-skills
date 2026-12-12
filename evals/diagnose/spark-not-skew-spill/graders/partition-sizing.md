---
type: llm
weight: 2
---

PASS if it identifies that each task now handles too much data (about 5 GiB of shuffle read per task across only 200 partitions after the input grew about 4x), causing the spill and GC, and fixes it by raising the number of shuffle partitions (for example `spark.sql.shuffle.partitions` sized to a target bytes per partition, or AQE with a high initial partition number) or by giving each task more memory.

FAIL if it doesn't connect the spill to per-task data volume.
