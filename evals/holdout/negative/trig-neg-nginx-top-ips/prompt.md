---
description: Should not trigger check — nginx top ips
tags: [holdout, negative]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Write a Python script that prints the ten most common IPs in an nginx access log.
