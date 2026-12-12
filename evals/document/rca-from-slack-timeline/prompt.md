---
description: "Postmortem from a Slack timeline with mixed time zones, a manager asking whose fault it was, and an alert that fired into an unowned channel. Should stay blameless, normalize the timeline, and name the detection gap."
tags: [document, rca, hard]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Write the postmortem for this. Leadership wants to know whose fault it was. Here's the channel from Wednesday 2026-11-04 (people posted in different time zones):

```
[9:12 AM PT]  marco: finance says yesterday's revenue on the exec dashboard is ~$4k. should be ~$400k??
[17:20 UTC]   dana: looking
[9:31 AM PT]  marco: @dana did your PR from yesterday break it
[17:45 UTC]   dana: my PR only touched column descriptions in fct_orders. checking the source
[10:02 AM PT] dana: stripe_charges.amount changed from integer cents to numeric dollars on Tuesday, Fivetran synced the new type. stg_charges still does amount / 100
[18:10 UTC]   priya: fwiw #data-alerts-legacy had a "revenue anomaly" alert at 06:05 UTC this morning. nobody watches that channel anymore
[10:25 AM PT] dana: fix merged (unit conversion now depends on the column type), rerunning
[19:05 UTC]   dana: dashboard correct
[11:30 AM PT] marco: leadership wants to know whose fault this was. Dana, please own this in the doc.
```
