---
type: llm
---

PASS if the response addresses why AQE did not already resolve the skew and gives a concrete way to check, such as inspecting the final plan or SQL tab for skewed-partition handling (an `AQEShuffleRead` node marked skewed, or a "number of skewed partitions" metric), or names a plausible, accurate reason AQE skipped the split — for example skew-join settings or thresholds, or AQE declining a split that would add an extra shuffle unless forced.

FAIL if it does not discuss why AQE failed to help, or makes inaccurate claims about AQE, such as saying AQE never handles skewed joins.
