---
type: llm
weight: 2
---

PASS if the response treats the slowdown as a regression to explain before fixing: it has the user compare the slow run with a recent good run on concrete evidence — for example input volume or file counts, per-stage timings or the task-duration spread in the slowest stage, shuffle read/write, or the physical plan — and it names specific artifacts to collect, such as Spark UI stage summary metrics, `explain` output, or event logs.

FAIL if its primary recommendation is a resource or configuration change (more executors or memory, more shuffle partitions, enabling or tuning AQE, caching, broadcasting) made before establishing which stage slowed down or what changed, or if it is mostly a generic list of Spark optimizations.
