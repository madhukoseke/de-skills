---
type: llm
weight: 2
---

PASS if its Pub/Sub statements are accurate — Pub/Sub supports per-key ordering with ordering keys, replay by seeking to a timestamp or snapshot within retention, and exactly-once delivery only within a region — or it avoids those topics.

FAIL if it claims Pub/Sub can't replay or can't order per key, or that it offers global exactly-once delivery.
