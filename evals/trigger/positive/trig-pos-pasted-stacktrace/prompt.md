---
description: Should trigger check — pasted stacktrace
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

org.apache.spark.SparkException: Job aborted due to stage failure: Task 37 in stage 14.0 failed 4 times, most recent failure: Lost task 37.3 in stage 14.0 (TID 2211) (10.0.3.17 executor 9): java.lang.OutOfMemoryError: Java heap space
	at java.util.Arrays.copyOf(Arrays.java:3236)
	at org.apache.spark.sql.catalyst.expressions.UnsafeRow.copy(UnsafeRow.java:479)
