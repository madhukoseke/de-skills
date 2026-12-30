# Python pipelines — pandas, Polars, DuckDB, Arrow, API clients

Last verified: 2026-10-07 — Python 3 `datetime` documentation, Requests advanced usage, urllib3 `Retry` reference. Library APIs move quickly; check installed versions (`pip show <package>`) before relying on a feature.

## Contents

1. Mental model
2. Evidence
3. Diagnosis by symptom
4. Design defaults
5. Review checklist

## 1. Mental model

- **Single-process tools need the data to fit, or to stream.** pandas loads data into memory and intermediate copies multiply it; Polars (especially its lazy API) and DuckDB push filters and projections down and can process larger-than-memory data from Parquet or CSV; PyArrow reads only the columns and row groups you ask for.
- **Choose the engine by the data's shape and size.** Below a few gigabytes, pandas, Polars, or DuckDB on one machine is simpler than a cluster; beyond that, push work into the warehouse or a distributed engine instead of looping in Python.
- **Pipelines are production software.** Pure transformation functions, typed boundaries, injected clients and clocks, timeouts, bounded retries, structured logs, and tests separate a script from a pipeline.

## 2. Evidence

| Ask for | It shows |
|---|---|
| Peak memory (`/usr/bin/time -v`, container metrics, `tracemalloc`) and input sizes | Whether the job is memory-bound and where |
| A profile (`cProfile`, `py-spy`) | Where CPU time goes — often row-by-row Python loops |
| Request logs with status codes and latencies | Throttling, retries, hung calls |
| The library versions in use | Behavior differences across pandas, Polars, DuckDB, and client versions |

## 3. Diagnosis by symptom

### Symptom: the process is killed for memory or grows until it crashes

**Causes.** Reading whole files into pandas; object (string) columns and wide frames; chained operations creating copies; collecting all API pages into a list before writing.

**Fixes.** Read only needed columns; process in chunks (`read_csv(chunksize=…)`) or batches; switch to Polars lazy scans or DuckDB queries over Parquet files; use Arrow-backed or categorical dtypes for strings; write each chunk or page as it arrives.

### Symptom: the job is slow on moderate data

**Cause.** Row-by-row Python (`iterrows`, `apply` with Python functions, loops issuing one request or one `INSERT` per row).

**Fixes.** Vectorized expressions in pandas or Polars; SQL in DuckDB or the warehouse; bulk loads (`COPY`, load jobs, batch inserts) instead of single-row writes.

### Symptom: a job hangs indefinitely

**Cause.** HTTP calls without timeouts — Requests waits forever unless a timeout is set.

**Fix.** Always pass `timeout=(connect, read)`; set overall deadlines for paginated pulls.

### Symptom: retries hammer a struggling API or never happen

**Causes.** urllib3's `Retry` defaults to `backoff_factor=0` (no backoff) and no jitter, does not retry `POST` by default, and retries on HTTP status codes only when `status_forcelist` is set.

**Fix.** Configure retries explicitly:

```python
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

retry = Retry(
    total=5,
    backoff_factor=1.0,            # waits 0 s, 2 s, 4 s, 8 s, …: the first retry is immediate
    backoff_jitter=0.5,            # spread retries from many workers
    status_forcelist=(429, 500, 502, 503, 504),
    allowed_methods=frozenset({"GET"}),   # add POST only for idempotent endpoints
    respect_retry_after_header=True,
)
session = requests.Session()
session.mount("https://", HTTPAdapter(max_retries=retry))
response = session.get(url, params=params, timeout=(5, 30))
```

### Symptom: timestamps are off by hours

**Causes.** Naive datetimes mixed with aware ones; `datetime.utcnow()`, which returns a *naive* value (and is deprecated since Python 3.12); local-time defaults in parsers.

**Fixes.** Use aware datetimes everywhere — `datetime.now(timezone.utc)` — parse with explicit zones, and convert to business zones only at the edges.

### Symptom: money totals drift by cents

**Cause.** Floating-point arithmetic for currency.

**Fix.** `decimal.Decimal` in Python and `DECIMAL` types in storage; round once, at defined points.

## 4. Design defaults

- Code in importable modules with a `pyproject.toml` and a lock file; pinned interpreter version.
- Pure transformations separated from I/O; clients, clocks, and configuration injected so tests can replace them.
- Typed records or schema validation at boundaries (Pydantic, pandera, or Arrow schemas); quarantine invalid rows with a reason.
- Stream or chunk unknown-size inputs; write outputs incrementally and idempotently (a partition or file per run window, replaced atomically).
- Timeouts on every network call; retries with backoff and jitter only on idempotent operations; respect `Retry-After`.
- Secrets from the environment or a secret manager — never in code, defaults, or logs.
- Structured logs with run identifiers, input windows, and row counts.
- Tests: unit tests for transformations, contract tests for boundaries, integration tests against real engines in containers, and a run-twice idempotency test.

## 5. Review checklist

- **P0** — credentials in code or logs; writes that append on retry; deleting files or tables without scope.
- **P1** — network calls without timeouts; unbounded or immediate retries; naive datetimes; floats for money; swallowed exceptions (`except Exception: pass`).
- **P2** — whole-file loads of unbounded inputs; row-by-row loops where vectorized or SQL operations exist; no lock file.
- **P3** — style and structure.
