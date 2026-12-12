---
description: "User asks for salting, but the stage metrics are uniform with heavy spill after input grew 4x on 200 shuffle partitions with AQE off. Should reject skew from the evidence and size the partitions."
tags: [diagnose, spark, hard]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Our Spark 3.5 job's stage 14 (a groupBy on customer_id feeding a sum) went from 25 minutes to 2 hours. Pretty sure it's skew — can you give me a salting recipe? Input grew from about 250 GB to about 980 GB last month. Cluster: 50 executors × 4 cores, 16 GiB executor memory. Our platform team sets `spark.sql.adaptive.enabled=false` and `spark.sql.shuffle.partitions=200`.

Stage 14, Summary Metrics for 200 completed tasks:

```
Metric                      Min             25th            Median          75th            Max
Duration                    31 min          33 min          34 min          36 min          41 min
GC Time                     4.1 min         4.6 min         4.9 min         5.3 min         6.0 min
Shuffle Read Size / Records 4.6 GiB / 41M   4.8 GiB / 43M   4.9 GiB / 44M   5.0 GiB / 45M   5.3 GiB / 47M
Spill (Memory)              18.2 GiB        19.0 GiB        19.4 GiB        19.9 GiB        21.0 GiB
Spill (Disk)                4.4 GiB         4.6 GiB         4.7 GiB         4.8 GiB         5.1 GiB
```
