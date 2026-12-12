---
description: "User blames the source export for 3% missing orders, but pasted per-stage counts show the loss at an inner join to a dimension that lands after the pipeline runs."
tags: [diagnose, data-quality, sql, hard]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

Finance says October's order count in fct_orders is about 3% below Shopify's own report. I think Shopify's export is dropping orders — how do I get them to fix it? Counts I pulled for October:

```
model                     rows
raw.shopify_orders        1,284,112
stg_orders                1,284,112
int_orders_dedup          1,284,019   -- 93 exact duplicate rows removed
int_orders_enriched       1,246,530
fct_orders                1,246,530
```

int_orders_enriched:

```sql
select o.*, c.segment, c.region
from {{ ref('int_orders_dedup') }} o
join {{ ref('dim_customer') }} c on c.customer_id = o.customer_id
```

dim_customer is rebuilt nightly from the CRM export, which lands around 05:00. The orders pipeline runs at 02:00.
