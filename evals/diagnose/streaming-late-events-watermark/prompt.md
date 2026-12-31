---
description: "A Structured Streaming windowed count misses offline-buffered mobile events that arrive hours late; the 10-minute watermark drops them."
tags: [diagnose, streaming, spark, hard]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Spark Structured Streaming job counts mobile app events per 5-minute window:

```python
(events
  .withWatermark("event_time", "10 minutes")
  .groupBy(F.window("event_time", "5 minutes"), "app_id")
  .count()
  .writeStream.outputMode("append").format("delta").start(path))
```

Product says counts are ~4% lower than the batch report, mostly for Android. Android clients buffer events offline and upload them hours later. Why the gap, and what are our options?
