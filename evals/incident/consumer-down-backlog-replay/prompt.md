---
description: "A Kafka consumer was down 6 hours with 24h retention and a non-idempotent ledger INSERT; on-call wants to scale out 4x immediately, past the 12-partition ceiling."
tags: [incident, streaming, kafka, hard]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Our payments consumer (Kafka -> Postgres upsert service) was down for 6 hours overnight; lag is ~50M messages and growing. Topic retention is 24 hours. The sink also writes a ledger_entries table with plain INSERTs. The topic has 12 partitions and the service normally runs 12 instances. On-call wants to restart it with 4x the instances right now to catch up. Good idea?
