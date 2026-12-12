---
description: "PySpark executors killed by YARN after adding a pandas UDF; the user wants to raise heap again. The cause is non-heap (Python worker) memory."
tags: [diagnose, spark, hard]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Our nightly PySpark job (Spark 4.0 on YARN) started failing after we added a pandas UDF that calls a scoring library. Executors die with:

```
ExecutorLostFailure (executor 14 exited caused by one of the running tasks) Reason: Container killed by YARN for exceeding physical memory limits. 18.6 GB of 18 GB physical memory used. Consider boosting spark.executor.memoryOverhead.
```

Config: `--executor-memory 16g --executor-cores 4`, no other memory settings. We already went from 12g to 16g executor memory and it still dies. Should we go to 24g?
