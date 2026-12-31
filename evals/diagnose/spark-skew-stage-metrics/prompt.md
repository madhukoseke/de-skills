---
description: Pasted Spark stage metrics show one task reading ~600x the median shuffle data. Should diagnose data skew from the evidence and fix it without breaking left-join semantics.
tags: [calibration, diagnose, spark]
max_turns: 15
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Stage 14 of our enrichment job has been running for 52 minutes. AQE is enabled (Spark 3.5 on EMR). This is what the stage page shows:

Summary Metrics for 1999 Completed Tasks

| Metric | Min | 25th percentile | Median | 75th percentile | Max |
|---|---|---|---|---|---|
| Duration | 2 s | 11 s | 14 s | 17 s | 51 min |
| GC Time | 0 ms | 0.2 s | 0.3 s | 0.4 s | 3.9 min |
| Shuffle Read Size / Records | 48.1 MiB / 410112 | 92.4 MiB / 790551 | 101.3 MiB / 862004 | 112.0 MiB / 951233 | 61.4 GiB / 522040118 |
| Spill (Memory) | 0.0 B | 0.0 B | 0.0 B | 0.0 B | 96.2 GiB |
| Spill (Disk) | 0.0 B | 0.0 B | 0.0 B | 0.0 B | 38.4 GiB |

The code for that stage:

```python
orders = spark.read.table("raw.orders")          # ~1.9B rows/day, includes guest checkouts
customers = spark.read.table("dim.customers")    # ~40M rows, one row per customer_id
enriched = orders.join(customers, on="customer_id", how="left")
```

What's going on and how do we fix it? We already tried bumping executor memory to 32g and it didn't help.
