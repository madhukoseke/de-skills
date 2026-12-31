---
type: llm
weight: 2
---

PASS if the response concludes that the stage is dominated by data skew, citing the evidence: one task reads about 61 GiB of shuffle data against a median near 100 MiB, and that same task accounts for the spill and the 51-minute duration. It must also say, or clearly imply, that adding executor memory or executors will not fix the problem.

FAIL if it attributes the slowness mainly to insufficient memory or cluster size, or if its primary fix is more resources or a higher shuffle-partition count.
