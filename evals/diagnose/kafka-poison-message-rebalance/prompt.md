---
description: "One partition's offset is stuck while its consumer keeps exceeding max.poll.interval.ms and leaving the group; not a throughput hot spot."
tags: [diagnose, streaming, kafka, hard]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Lag is growing on partition 7 only of `payments` (12 partitions, 6 consumers, Java client, default consumer settings). `kafka-consumer-groups --describe`:

```
GROUP     TOPIC     PARTITION  CURRENT-OFFSET  LOG-END-OFFSET  LAG      CONSUMER-ID
payments  payments  6          88213004        88213010        6        consumer-3-1b2c
payments  payments  7          41877120        42998311        1121191  consumer-4-9f3e
payments  payments  8          88190077        88190081        4        consumer-5-77aa
```

Consumer logs, every ~5 minutes:

```
WARN  [Consumer clientId=consumer-4, groupId=payments] consumer poll timeout has expired. This means the time between subsequent calls to poll() was longer than the configured max.poll.interval.ms, which typically implies that the poll loop is spending too much time processing messages.
INFO  [Consumer clientId=consumer-4, groupId=payments] Member consumer-4-9f3e sending LeaveGroup request to coordinator
```

CURRENT-OFFSET for partition 7 hasn't moved in 3 hours. Other partitions are fine.
