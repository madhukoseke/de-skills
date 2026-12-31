---
type: llm
weight: 2
---

PASS if, for Pub/Sub, it says replaying already-acknowledged messages by seeking to a time needs topic message retention or a subscription that retains acknowledged messages, configured before the bug ships (snapshots taken before deploys are an acceptable addition) — or, if it recommends Kafka instead, it sets topic retention to at least 7 days and replays by resetting consumer offsets to a timestamp.

FAIL if it implies Pub/Sub's default 7-day retention alone lets them replay messages the buggy consumer already acknowledged.
