---
description: "Daily totals near midnight are attributed to the wrong day: UTC timestamps truncated with DATE() for a Pacific-time business, including a DST transition day."
tags: [diagnose, data-quality, sql]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Finance says our daily sales for 2026-03-08 and some other days don't match their report — we're off by a few percent, and it's always orders near midnight. Our model: `select date(created_at) as sales_date, sum(amount) from orders group by 1`. created_at is a TIMESTAMP stored in UTC; the business runs on Pacific time. What's wrong?
