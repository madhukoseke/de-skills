---
description: "A partitioned Spark write creates ~180k tiny files per day. Should fix it by clustering data by the partition columns before writing, not with coalesce(1)."
tags: [diagnose, spark]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Our daily Spark job writes clickstream to S3 like this:

```python
events.write.mode("append").partitionBy("event_date", "country").parquet("s3://lake/clickstream")
```

Each run now produces ~180,000 files averaging 40 KB, and Athena queries on the table got much slower and more expensive. Input is ~70 GB/day across 150 countries; spark.sql.shuffle.partitions is 1200. What's causing this and how do we fix it without breaking the downstream readers?
