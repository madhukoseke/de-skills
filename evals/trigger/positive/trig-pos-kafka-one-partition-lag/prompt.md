---
description: Should trigger check — kafka one partition lag
tags: [trigger, positive]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

consumer lag keeps climbing on partition 7 only, the other 11 partitions are fine. 6 consumers in the group. ideas?
