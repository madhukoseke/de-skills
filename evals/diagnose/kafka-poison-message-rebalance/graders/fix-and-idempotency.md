---
type: llm
weight: 2
---

PASS if it proposes getting past or isolating the problem record without silently losing data — for example inspecting the records at the stuck offset, routing failures to a dead-letter topic, or bounding work per poll.

FAIL if it resets offsets to latest or skips ahead without flagging the data loss.
