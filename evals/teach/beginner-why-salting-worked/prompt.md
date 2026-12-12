---
description: "A beginner asks why salting fixed their skewed join. Should explain with their own numbers, at their level, with real caveats."
tags: [teach, spark]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Yesterday you helped me fix a skewed join by salting the key — our job went from 2 hours to 25 minutes. The Spark UI showed one task taking 1h50m while the other 199 took about 40 seconds. I'm pretty new to Spark: why did salting fix it, and is there anything I should watch out for?
