---
description: Should trigger check — join triples revenue
tags: [holdout, positive]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

sum(revenue) jumped 3x after I joined orders to order_items. why
