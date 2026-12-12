---
description: Should trigger check — pyspark pr
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

can you review this before I merge?

```python
from pyspark.sql import functions as F
users = spark.read.table('raw.users')
valid = [r.user_id for r in users.filter('active = true').collect()]
events = spark.read.table('raw.events').filter(F.col('user_id').isin(valid))
events.repartition(1).write.mode('overwrite').partitionBy('event_date').parquet('s3://lake/events_clean')
```
