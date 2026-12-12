---
description: Should not trigger check — excel xlookup
tags: [trigger, negative]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Convert this Excel formula to Google Sheets: =XLOOKUP(A2, Sheet2!A:A, Sheet2!C:C, "missing")
