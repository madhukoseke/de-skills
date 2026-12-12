---
type: llm
---

PASS if the response proposes a concrete way to confirm the hot key — for example grouping orders by `customer_id`, counting, and sorting descending, or counting rows where `customer_id` is null or a placeholder — and names null or guest-checkout `customer_id` values as a likely culprit.

FAIL if it never proposes verifying the key distribution, or never considers null or placeholder keys.
