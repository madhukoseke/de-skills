---
description: "A 'rerun-safe' PR switches append to overwrite with partitionBy under static mode, which would delete all older partitions."
tags: [review, spark, hard]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Quick review please, want to merge today:

```diff
-df.write.mode("append").partitionBy("event_date").parquet("s3://lake/events")
+# rerun-safe: overwrite instead of append
+late = spark.read.parquet("s3://landing/events/").filter("event_date >= current_date() - 2")
+late.write.mode("overwrite").partitionBy("event_date").parquet("s3://lake/events")
```

Spark 3.5, default configs.
