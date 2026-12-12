---
description: "Real-time fraud scoring at 150 ms p99 where the CTO wants end-to-end exactly-once. Should state guarantees per boundary and keep scoring synchronous with a fallback, and catch that the proposed exactly-once Kafka sink ties decision latency to the checkpoint interval."
tags: [design, streaming, hard]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Design real-time fraud scoring for card payments: score each authorization within 150 ms p99, using features like "number of transactions for this card in the last 10 minutes". Our CTO wants a guarantee that every transaction is scored exactly once, end to end. Events come through Kafka; decisions go back to the payment gateway and to a Postgres case-management DB.

The CTO's proposal: Flink with exactly-once checkpointing every 60 seconds writes each decision to a `fraud-decisions` Kafka topic through the exactly-once Kafka sink, and the gateway consumes that topic with our standard consumer config. Does that work?
