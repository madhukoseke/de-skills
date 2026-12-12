---
type: llm
weight: 2
---

PASS if the 150 ms decision path is synchronous (the gateway calls a low-latency scoring service that reads precomputed features, for example from an online store fed by the stream), with a defined fallback when scoring times out (rules or a default decision).

FAIL if every authorization waits on a stream-processing round trip with no fallback.
