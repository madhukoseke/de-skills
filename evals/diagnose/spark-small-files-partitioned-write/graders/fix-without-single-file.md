---
type: llm
weight: 2
---

PASS if the fix clusters rows by the partition columns before writing (for example repartition on event_date and country, optionally capping records per file) or compacts the small files toward much larger files.

FAIL if it recommends coalesce(1) or repartition(1) for the whole output, or only tunes spark.sql.shuffle.partitions.
