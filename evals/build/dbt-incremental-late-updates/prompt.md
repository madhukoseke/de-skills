---
description: "Fix a dbt incremental model that misses late updates and duplicates updated rows from an append-only outbox source; add tests. Graded on the produced files."
tags: [build, dbt]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit]
---

Fix models/fct_orders.sql so late-arriving updates (up to 3 days late) are captured, without full refreshes. `shop.orders` is our app's outbox log: every status change appends a new row with the same order_id and a newer updated_at. We're on dbt with Snowflake. Add tests that would have caught the problem.
