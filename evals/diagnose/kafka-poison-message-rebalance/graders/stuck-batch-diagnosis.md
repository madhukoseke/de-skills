---
type: llm
weight: 2
---

PASS if it concludes that the partition-7 consumer keeps exceeding max.poll.interval.ms on the same batch (likely a slow or poison record), is removed from the group, and restarts from the last committed offset, so the offset never advances.

FAIL if it treats this as throughput skew and recommends adding partitions or consumers as the main fix.
