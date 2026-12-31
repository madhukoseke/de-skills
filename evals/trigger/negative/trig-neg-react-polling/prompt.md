---
description: Should not trigger check — react polling
tags: [trigger, negative]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Build a React component with Recharts that polls our /metrics API every 5 seconds and shows a line chart.
