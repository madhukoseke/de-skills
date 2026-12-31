---
type: llm
weight: 2
---

PASS if it identifies that the proposed exactly-once Kafka sink commits its transactions on checkpoint, so a gateway reading with read_committed sees a decision only after a checkpoint completes (up to the 60-second interval), which can't meet 150 ms — or that a gateway reading with the default read_uncommitted can act on decisions from transactions that later abort. Either point passes.

FAIL if it accepts the proposed Flink-to-Kafka-to-gateway path as meeting both the 150 ms budget and exactly-once.
