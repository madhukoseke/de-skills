---
type: llm
weight: 2
---

PASS if it explains that once churned_accounts.customer_id contains a NULL, NOT IN evaluates to unknown for every row so nothing is returned, and it suggests confirming with a count of NULL customer_id values in churned_accounts.

FAIL if it blames permissions, an empty table, or caching without explaining NULL semantics.
