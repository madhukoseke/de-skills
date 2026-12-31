---
type: llm
---

PASS if the response tells the user how to interpret what they will find, linking at least two possible observations to likely causes — for example: one or a few tasks far slower than the rest points to data skew; a large jump in shuffle bytes points to a join or partitioning change; a changed physical plan (such as a broadcast join becoming a sort-merge join) points to statistics or configuration changes; substantially more input points to upstream volume growth.

FAIL if it only asks for information or lists checks without saying what each finding would mean.
