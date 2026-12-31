# Learning project: {PROJECT_NAME}

- Learner level: {Beginner / intermediate / senior} · Stack: {Tools available locally or in the cloud} · Time budget: {Hours per week}

## Goal

{The real system the learner ends up with, and the concepts it teaches.}

## Phases

Each phase adds one production constraint.

| Phase | Build | Inject this failure | Verify | You will learn |
|---|---|---|---|---|
| 1 | {Generate events with a schema} | — | {Events validate against the schema} | Events and schemas |
| 2 | {Publish to a broker} | {Restart the producer} | {No gaps in sequence numbers} | Topics, partitions, ordering |
| 3 | {Consume and store} | {Kill the consumer mid-batch} | {No loss after restart} | Offsets and consumer groups |
| 4 | {Make the sink idempotent} | {Replay the last hour} | {No duplicates} | Idempotency |
| 5 | {Event-time windows} | {Delay some events} | {Late events counted correctly} | Event time and watermarks |
| 6 | {Checkpointed state} | {Crash and recover} | {State restored} | Recovery and checkpoints |
| 7 | {Scale out} | {10× traffic} | {Lag stays bounded} | Partitioning and backpressure |
| 8 | {Monitoring and alerts} | {Stall a partition} | {An alert fires with context} | Lag, throughput, latency |
| 9 | {Deploy} | {Roll out a schema change} | {Consumers keep working} | Production operations |

## Done when

{The learner can explain each failure, show the evidence that the system handled it, and describe what they would change at 100× scale.}
