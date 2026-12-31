---
description: Should trigger check — kafka vs pubsub
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Kafka or Pub/Sub for us? We're all-in on GCP, ~20k events/sec, and we need to replay a week of history when a consumer has a bug.
