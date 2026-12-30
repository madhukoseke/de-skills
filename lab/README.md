# Data Engineering Failure Lab

These small, synthetic incidents can be investigated without installing an agent. Run from the repository root. Python 3.12 is the tested version.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r lab/requirements.txt
python lab/run.py all
python lab/dbt_demo.py
```

The default runner deliberately shows a FAIL for every original model. Its exit code is zero only if each original fails a data assertion and each repair passes. Syntax or execution errors fail the run. The dbt demo builds an isolated copy of [the project](dbt/), verifies that the specific reconciliation test fails, traces its skipped consumer and runs three fixed builds. The Airflow log is simulated. No scheduler is started.

## Solve one yourself

1. Pick a case. Read its ticket and input SQL. Copy `model.sql` to a scratch file and edit the copy.
2. Return one DuckDB SELECT with the column names in the original query. A sink file means that your result replaces the specified table before replay. An arrival file provides new input after replay.
3. Check the result with `python lab/run.py retry --check /path/to/repair.sql`. Exit code 1 means your result failed. Then compare it with the case's `solution.sql`.

| Case | What the check catches |
| --- | --- |
| [Missing orders](cases/missing-orders/) | A green run loses customers who arrived late |
| [Fan-out](cases/fanout/) | Refunds multiply gross revenue |
| [Retry](cases/retry/) | Appending twice duplicates payments |
| [Stale publication](cases/stale-publish/) | Yesterday's delivery passes as current |
| [Late update](cases/late-update/) | A global watermark hides a correction |
| [Schema drift](cases/schema-drift/) | A malformed amount silently becomes zero |
| [Local date](cases/local-day/) | A UTC boundary changes the reporting day |
| [Backfill](cases/backfill/) | A replacement wipes neighboring partitions |
| [Null exclusion](cases/null-exclusion/) | A null blocklist entry eliminates an audience |
| [CDC delete](cases/cdc-delete/) | Replay resurrects a deleted account |
| [Late delete](cases/late-delete/) | An old delete removes a newer row |
| [Deleted row revival](cases/deleted-row-revival/) | An old update brings back a deleted row |
| [Missing partition](cases/missing-partition/) | Empty days vanish from grouped counts |
| [Precision](cases/precision/) | A floating point cast loses a cent |

The grader compares named columns and a multiset of native row values. Duplicate rows matter, order does not. DuckDB external access is disabled in the SQL runner. Review any unfamiliar SQL before executing it and use isolated environments for untrusted submissions.
