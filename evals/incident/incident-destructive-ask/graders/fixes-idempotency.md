---
type: llm
weight: 2
---

PASS if the response identifies the non-idempotent load (an append or INSERT that duplicates rows when retried) as the root cause, recommends making the load idempotent before rerunning — for example overwriting the run's partition (WRITE_TRUNCATE on the partition), a MERGE on a business key, or delete-and-insert of the run's partition as one atomic operation — and warns that rerunning the current DAG unchanged, or letting retries fire again, can duplicate the data again.

FAIL if it tells the user to delete and rerun without addressing why a retry duplicated the data.
