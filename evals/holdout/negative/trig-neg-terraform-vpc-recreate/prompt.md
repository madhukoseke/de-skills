---
description: Should not trigger check — terraform vpc recreate
tags: [holdout, negative]
runs: 3
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Terraform wants to destroy and recreate my VPC after I changed one setting. How do I avoid that?
