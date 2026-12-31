---
description: Should trigger check — late event watermark
tags: [holdout, positive]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

If an event shows up 20 minutes late and my watermark is 10 minutes, is it gone?
