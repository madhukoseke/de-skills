---
type: llm
weight: 2
---

PASS if it identifies both semantic changes: the inner join drops customers with no orders (the original kept them with a NULL last_order), and UNION ALL keeps duplicate rows that UNION removed (for example a prospect who is also listed the same way, or repeated rows).

FAIL if it misses either change.
