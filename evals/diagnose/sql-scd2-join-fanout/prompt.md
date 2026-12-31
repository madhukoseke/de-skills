---
description: "Revenue inflated ~1.6x after joining facts to a type 2 dimension on the business key alone. Needs an as-of join, not DISTINCT."
tags: [diagnose, sql, hard]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Revenue in our new `fct_orders_enriched` model is ~1.6x what finance reports, but only for the last quarter. The model:

```sql
select o.order_id, o.order_ts, o.amount, c.segment
from fct_orders o
join dim_customer c on c.customer_id = o.customer_id
```

`dim_customer` is a type 2 dimension (customer_id, segment, valid_from, valid_to, is_current). Marketing started re-segmenting customers monthly last quarter. What's wrong and what's the fix?
