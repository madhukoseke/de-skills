---
type: llm
---

PASS if it handles existing data without breaking readers — for example compacting through a table format, or writing new files and swapping them in, rather than deleting files under active queries.

FAIL if it rewrites existing partitions in place with no regard for readers.
