---
type: llm
weight: 2
---

PASS if it explains that events arriving later than the watermark allows (about 10 minutes behind the latest event time seen) belong to windows that are already finalized in append mode and are dropped, so offline-buffered Android events are never counted.

FAIL if it blames duplicates, the Delta sink, or processing-time windows.
