---
description: "Move ~60 Hive tables (300 TB) to Iceberg without a full rewrite and without breaking Spark and Trino readers."
tags: [migrate, iceberg]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

We have ~60 Hive tables (Parquet, partitioned by dt) on S3 that Spark and Trino read. We want to move to Iceberg without copying 300 TB if we can avoid it, and without breaking readers. Plan?
