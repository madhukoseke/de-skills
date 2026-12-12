---
type: llm
weight: 2
---

PASS if it warns that replaying into the plain INSERT on ledger_entries can create duplicate ledger rows and proposes making that write idempotent — for example a unique key with an upsert.

FAIL if it ignores the ledger INSERT.
