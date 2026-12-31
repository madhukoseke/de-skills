---
description: A sudden Spark regression with no evidence attached. Should investigate what changed (good run versus bad run) before prescribing any tuning.
tags: [calibration, diagnose, spark]
max_turns: 15
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

our nightly pyspark job on EMR processes ~2TB/day and usually finishes in about 40 min. last night it took 3h10m and nobody deployed anything afaik. what should we do to fix it?
