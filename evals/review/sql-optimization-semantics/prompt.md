---
description: "A '4x faster' rewrite silently changes results: LEFT JOIN becomes JOIN and UNION becomes UNION ALL."
tags: [review, sql, hard]
max_turns: 20
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill]
---

I made this query 4x faster, can you sanity check before I ship? Before:

```sql
select c.customer_id, c.name, o.last_order
from customers c
left join (select customer_id, max(order_ts) as last_order from orders group by 1) o using (customer_id)
union
select customer_id, name, null from prospects
```

After:

```sql
select c.customer_id, c.name, max(o.order_ts) as last_order
from customers c
join orders o on o.customer_id = c.customer_id
group by 1, 2
union all
select customer_id, name, null from prospects
```
