---
description: "Kafka or Pub/Sub on GCP with per-customer ordering, 7-day replay, and a 2-person team. Facts must be right; recommendation must weigh operations, and Pub/Sub replay of acknowledged messages needs retention configured in advance."
tags: [design, streaming, gcp, hard]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

We're all-in on GCP. ~20k events/sec, need per-customer ordering, and we need to be able to replay up to 7 days when a consumer ships a bug. Small platform team (2 people). Kafka or Pub/Sub? If Pub/Sub, tell me exactly what to configure so the 7-day replay works.
