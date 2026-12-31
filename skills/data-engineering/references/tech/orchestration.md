# Orchestration — Airflow, Cloud Composer, MWAA, Dagster, Prefect, dbt

Last verified: 2026-10-07 — Apache Airflow stable documentation (Airflow 3: upgrading guide, configuration reference, timetables, best practices); cron-preset timetable default re-checked 2026-11-08 against Airflow 3.4. Many teams still run Airflow 2 on Cloud Composer or MWAA; differences are called out. Check the installed version (`airflow version`) before using APIs.

## Contents

1. Mental model
2. Evidence
3. Diagnosis by symptom
4. Design defaults
5. Dagster, Prefect, and dbt orchestration
6. Review checklist
7. Airflow 2 → 3 facts

## 1. Mental model

- The **scheduler** creates DAG runs from each DAG's timetable and queues task instances when their dependencies are met; an **executor** runs them on workers. A separate DAG processor parses DAG files repeatedly, so top-level code in a DAG file runs on every parse.
- **Logical date and data interval.** With a *data-interval* timetable, a run covers `[data_interval_start, data_interval_end)` and is triggered at the end of that interval — the classic "yesterday's run executes today". With a *trigger* timetable, `data_interval_start` and `data_interval_end` are both the trigger time. Airflow 3 uses trigger timetables for cron schedules by default (see §7).
- **Retries** re-run a task instance after failure. Retries are only safe when the task is idempotent for its window: running it twice must leave the same result as once.
- **Concurrency limits stack**: global `parallelism` (32 by default), per-DAG `max_active_runs` and `max_active_tasks`, pools (for external systems), and executor capacity. A task waits until every limit has room.
- Airflow 3 moved metadata-database access behind the API server: task code no longer talks to the metadata database directly.

## 2. Evidence

| Ask for | It answers |
|---|---|
| The **first failed try's** task log (not the last retry's) | The original error before retries changed the picture |
| The run's task states and try numbers | Where the chain broke; what was skipped, upstream-failed, or retried |
| The DAG's schedule/timetable, `catchup`, `start_date`, and the run's logical date and data interval | Whether the run processed the window you think it did |
| DAG processor / import-error logs | Parse failures and timeouts that make DAGs disappear or stop updating |
| Scheduler logs, pool and queue occupancy | Why tasks sit in scheduled or queued |
| Worker resource metrics (memory, restarts) | Tasks killed by the platform rather than failing on their own |

## 3. Diagnosis by symptom

### Symptom: a downstream task failed or a dashboard is stale

Reconstruct the chain ([modes/diagnose.md](../modes/diagnose.md) §3). Typical pattern: a sensor timed out or an upstream task was skipped; downstream ran anyway because of a permissive trigger rule (`all_done`, `none_failed`) or read a table that wasn't refreshed; the dashboard served yesterday's data with no alert. Fix the first failure, then make the dependency explicit (default `all_success`, or data-aware scheduling on assets/datasets) and add a freshness check on the published table.

### Symptom: duplicates after a retry

**Cause.** A task appended data, timed out or failed *after* writing, and the retry appended again. Orchestrator retries are at-least-once by nature.

**Fix.** Make the task idempotent for its window: overwrite the partition for the run's logical date or data interval, or `MERGE` on a key. Repair existing data atomically (replace affected partitions from a deduplicated query) before re-enabling the schedule.

### Symptom: a DAG is missing, stale in the UI, or shows import errors

**Causes.** An import error; a parse that exceeds `dagbag_import_timeout` (30 seconds by default) because top-level code calls databases or APIs, or builds huge dynamic structures.

**Fix.** Move work out of module scope into tasks; keep parsing fast and side-effect free; read variables and connections inside tasks, not at import time.

### Symptom: tasks sit in scheduled or queued

**Discriminating checks.** Pool slots in use; `parallelism` and per-DAG limits; executor or worker capacity; sensors occupying worker slots for hours.

**Fixes.** Run long waits as deferrable operators or sensors in `reschedule` mode with a `timeout`; size pools to what the external system tolerates; raise limits only when workers have headroom; split backfills from daily runs with separate pools or `max_active_runs`.

### Symptom: tasks die without a Python traceback

**Causes.** The worker process was killed — memory limits on Kubernetes or Celery workers, node preemption, or heartbeat loss — so the task is marked failed or a zombie.

**Fix.** Check worker memory and restart history; move heavy data processing out of the worker into the engine built for it (warehouse SQL, Spark, a job service); set `execution_timeout` so hung tasks fail predictably.

### Symptom: a flood of runs appeared (backfill storm)

**Cause.** `catchup` enabled with a `start_date` far in the past, or a schedule change that created many missed intervals. Airflow 3 defaults `catchup` to False; Airflow 2 defaulted it to True through `catchup_by_default`.

**Fix.** Set `catchup` explicitly on every DAG; run historical loads as deliberate, bounded backfills with capped concurrency.

### Symptom: after upgrading to Airflow 3, runs process the wrong window

**Cause.** Cron schedules — including bare presets such as `schedule="@daily"` — now default to `CronTriggerTimetable` (`create_cron_data_intervals = False`; an explicit timetable instance is unaffected), whose runs have `data_interval_start == data_interval_end ==` the trigger time and whose logical date is the trigger time. A task that templated its window from the data interval now gets a zero-length window; one keyed on `{{ ds }}` processes a different day than before.

**Fix.** Choose deliberately: set `create_cron_data_intervals = True` (or schedule with `CronDataIntervalTimetable`) to keep interval semantics, or compute the window explicitly in the task from the trigger time. Reconcile a few runs' outputs before and after the upgrade.

### Symptom: templates or XComs break after upgrading to Airflow 3

**Causes.** Removed context variables (`execution_date`, `next_ds`, `prev_ds`, `tomorrow_ds`, `yesterday_ds`, and related names) raise errors; `xcom_pull()` without `task_ids` now reads only the current task, where Airflow 2 searched the whole run; SubDAGs and SLAs are gone (TaskGroups and assets; Deadline Alerts); `airflow.datasets.Dataset` became `airflow.sdk.Asset`.

**Fix.** Run the upgrade guide's checks and ruff rules, replace removed variables with `logical_date` and data-interval values, and pass `task_ids` explicitly.

## 4. Design defaults

- **Thin DAGs.** Orchestration coordinates; tested modules, SQL files, or engines do the work.
- **Idempotent tasks keyed on the run's window**, never on wall-clock time — so retries, reruns, and backfills reproduce results. On Airflow 3 cron schedules (including presets such as `@daily`), the default trigger timetable makes `ds`, the logical date, and `data_interval_start` the trigger day, not the previous day: derive the window explicitly or opt into `CronDataIntervalTimetable` before replacing `now()` with them.
- **Retries with backoff** on tasks that touch external systems: `retries`, `retry_delay`, `retry_exponential_backoff=True`, `max_retry_delay`. Instance-wide `default_task_retries` is 0, so set retries deliberately. Fail fast on data and code errors.
- **`execution_timeout`** on every task; **`timeout`** plus `reschedule` mode or deferrable operators on sensors.
- **Pools** for every external system with limited capacity (source databases, APIs, warehouses).
- **Explicit `catchup`**, start dates, and schedules; bounded, documented backfills.
- **Domain-scoped DAGs** with cross-DAG dependencies through assets (datasets in Airflow 2), not one DAG for everything.
- **Dynamic task mapping** (`expand()`) for fan-out over files or partitions, rather than generating thousands of static tasks at parse time.
- **Secrets** through connections and a secrets backend; nothing sensitive in DAG code, variables printed to logs, or XComs.
- **Failure notifications** with an owner and the run context (DAG, task, window, log link).

## 5. Dagster, Prefect, and dbt orchestration

- **Dagster** models pipelines as software-defined assets with partitions, sensors, schedules, and asset checks. Make partitions match your idempotent write unit and put data-quality checks on the asset itself.
- **Prefect** runs flows and tasks with per-task retries, caching, and deployments on work pools. The same idempotency rules apply: retries re-execute side effects.
- **dbt** under an orchestrator: run `dbt build` with selectors per domain or layer, not one monolithic run; use state-based selection (`state:modified+`) in CI; surface test failures as task failures. Tools such as Astronomer Cosmos map dbt models to Airflow tasks for per-model retries and visibility.

## 6. Review checklist

- **P0** — appends in retried tasks; credentials in DAG code; destructive operations without scope or recovery.
- **P1** — windows derived from `now()`, or, on Airflow 3 cron schedules, from `ds` or `data_interval_start` read as the previous day; permissive trigger rules that publish after upstream failure; sensors with no timeout; Airflow 3 upgrades that keep removed context variables or interval assumptions; missing `execution_timeout`.
- **P2** — database or API calls at module scope; one DAG for every domain; no pools around shared external systems; implicit `catchup`; failure alerts without owners.
- **P3** — naming, task grouping, documentation strings.

## 7. Airflow 2 → 3 facts

| Topic | Airflow 2 | Airflow 3 |
|---|---|---|
| `catchup_by_default` | True | False |
| Cron schedule default | Data-interval timetable | `CronTriggerTimetable` (`create_cron_data_intervals = False`) |
| Removed context variables | — | `execution_date`, `next_ds`, `prev_ds`, `tomorrow_ds`, `yesterday_ds`, and related names |
| `xcom_pull()` without `task_ids` | Searches all tasks in the run | Current task only |
| SubDAGs / SLAs | Deprecated | Removed (TaskGroups and assets; Deadline Alerts) |
| Datasets | `airflow.datasets.Dataset` | `airflow.sdk.Asset` |
| Metadata DB access from tasks | Direct | Through the API server only |
| REST API | `/api/v1` | Replaced by the FastAPI-based API |
| Defaults (stable docs) | — | `dagbag_import_timeout` 30 s, `min_file_process_interval` 30 s, `dag_file_processor_timeout` 50 s, `default_task_retries` 0, `max_active_runs_per_dag` 16, `parallelism` 32 |
