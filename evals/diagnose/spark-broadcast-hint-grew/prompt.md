---
description: "A forced broadcast of a table that grew to 6 GB OOMs the driver; the user wants a 32g driver. Should remove the hint and let Spark pick the join."
tags: [diagnose, spark]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Job that's been fine for a year now fails at the driver:

```
java.lang.OutOfMemoryError: Not enough memory to build and broadcast the table to all worker nodes. As a workaround, you can either disable broadcast by setting spark.sql.autoBroadcastJoinThreshold to -1 or increase the spark driver memory by setting spark.driver.memory to a higher value.
```

The join is `orders.join(F.broadcast(customers), "customer_id")`. customers used to be ~200 MB; after a merger it's ~6 GB. Driver has 8g. Should I just give the driver 32g?
