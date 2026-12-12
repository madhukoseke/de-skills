---
type: llm
weight: 2
---

PASS if it points out that the consumer group can't use more instances than the topic's 12 partitions, so going from 12 to 48 instances leaves 36 idle and adds no throughput — and that faster catch-up has to come from faster per-partition processing (for example batching sink writes) rather than more instances.

FAIL if it endorses 4x instances as a way to catch up faster without noting the partition limit.
