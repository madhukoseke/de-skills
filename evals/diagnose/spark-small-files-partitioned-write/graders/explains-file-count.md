---
type: llm
weight: 2
---

PASS if it attributes the file count to many write tasks each writing their own file into many (event_date, country) partitions, because rows aren't clustered by the partition columns before the write.

FAIL if it blames S3, Athena, or compression.
