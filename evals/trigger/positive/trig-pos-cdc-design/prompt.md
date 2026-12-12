---
description: Should trigger check — cdc design
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Design a CDC pipeline from Postgres into Iceberg on S3. About 5k writes/sec at peak, analysts want data within 15 minutes, team of three engineers.
