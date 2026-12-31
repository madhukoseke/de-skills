---
type: llm
weight: 2
---

PASS if it warns that the replication slot retains WAL while the connector is down or lagging, so the source database's disk can fill, and says to monitor slot lag or cap retained WAL.

FAIL if it doesn't mention replication-slot WAL retention.
