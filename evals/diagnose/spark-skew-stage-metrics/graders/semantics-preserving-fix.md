---
type: llm
weight: 2
---

PASS if the main fix keeps every order row, preserving left-join semantics — for example by separating null or hot keys, joining only the keyed rows, and unioning the rest back; or by salting the hot key — and the response says how to confirm the output is unchanged, such as checking that the output row count equals the orders row count.

FAIL if the proposed fix would silently drop the null-key orders (for example by filtering nulls out or switching to an inner join) without stating that this changes the result, or if it gives no way to validate the fix.
