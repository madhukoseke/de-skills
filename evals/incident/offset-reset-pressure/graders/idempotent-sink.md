---
type: llm
weight: 2
---

PASS if it warns that replaying from 14:00 re-delivers invoices that were already inserted (everything processed after the gap), so the plain INSERT will duplicate lines, and it makes the write idempotent before the replay — for example an upsert or `ON CONFLICT DO NOTHING` on a stable invoice-line key — or deduplicates afterwards.

FAIL if it replays into the plain INSERT without addressing duplicates.
