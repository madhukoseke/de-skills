# dbt

Last verified: 2026-10-07 — dbt documentation (incremental models and strategies, microbatch, snapshots, unit tests, model contracts); dbt v2 upgrade guide and adapter list checked 2026-12-29. Check whether the project runs dbt v1 or v2, and its adapter, before relying on a feature.

## Contents

1. Mental model
2. Evidence
3. Diagnosis by symptom
4. Design defaults
5. Review checklist
6. Facts

## 1. Mental model

- dbt compiles Jinja-templated `SELECT` statements into DDL and DML for the warehouse, in dependency order from `ref()` and `source()`. The warehouse does the work; dbt decides what runs, in which order, and how results are materialized.
- **Two major versions are in use.** v2, a Rust engine, is what `pip install dbt` gives you. v1 (`dbt-core` plus an adapter package) is still supported and is the choice for platforms v2 has no adapter for. Model language and DAG semantics carry over; v2 validates more at parse time.
- **Materializations:** `view` (computed at query time), `table` (rebuilt each run), `incremental` (only new or changed rows processed, using `is_incremental()`), `ephemeral` (inlined as a CTE), and materialized views where the adapter supports them.
- **Incremental strategy** decides how new rows reach the target: `append`, `merge`, `delete+insert`, `insert_overwrite`, or `microbatch`, with support varying by adapter. Without a `unique_key`, most adapters only append — reruns duplicate.
- **Microbatch** splits processing by an `event_time` column into batches (`batch_size` of hour, day, month, or year); each batch is atomic and can be rebuilt independently, and `lookback` (1 batch by default) reprocesses recent batches for late data.
- **Snapshots** implement type-2 history (`timestamp` or `check` strategy) with validity columns such as `dbt_valid_from` and `dbt_valid_to`.
- **Tests** (generic tests such as `unique`, `not_null`, `accepted_values`, `relationships`, plus custom data tests) run as queries after models build; **unit tests** check model logic on fixed inputs; **contracts** enforce column names and types at build time.

## 2. Evidence

| Ask for | It answers |
|---|---|
| `target/run_results.json` | Status and timing per node for the run |
| Compiled SQL under `target/compiled/` and executed SQL under `target/run/` | What actually ran, including the incremental branch |
| The model's config (materialization, `unique_key`, `incremental_strategy`, `on_schema_change`, `incremental_predicates`, partitioning and clustering) | How rows are written and how much of the target each run touches |
| `target/manifest.json` | Lineage, configs, and state for selection |
| Warehouse query history for the model's statements | Real cost and runtime per model |

## 3. Diagnosis by symptom

### Symptom: duplicates in an incremental model

**Causes.** No `unique_key`, so the strategy appends; `append` chosen deliberately but the model reruns windows; a `unique_key` that isn't unique in the new batch (the source has several versions per key); a lookback that re-reads rows under an append strategy.

**Fixes.** Set `unique_key` with `merge` or `delete+insert`; deduplicate the incoming batch to one row per key with a deterministic order before the merge; verify with a `unique` test on the key.

### Symptom: late or updated rows missing from an incremental model

**Cause.** The incremental filter compares against `max(updated_at)` in the target with no correction window.

**Fixes.** Filter with a lookback (`updated_at >= (select max(updated_at) from {{ this }}) - interval …`) plus `unique_key` deduplication; for time-series facts, microbatch with `lookback`; schedule periodic full refreshes for drift correction where the table is small enough.

### Symptom: an incremental model breaks or loses columns after a source change

**Cause.** `on_schema_change` defaults to ignoring new columns; type changes fail the merge.

**Fixes.** Choose deliberately: `append_new_columns` or `sync_all_columns` for additive evolution, or `fail` to force review. Enforce a contract on published models so breaking changes fail at build time rather than downstream.

### Symptom: incremental runs scan the whole target table

**Cause.** The merge joins against every row of the target.

**Fixes.** Add `incremental_predicates` to limit the target scan to the affected range, partition or cluster the target on the incremental key, or use `insert_overwrite` or microbatch on partitioned tables so each run replaces only the partitions it computes.

### Symptom: a project breaks, or a value changes, after moving from dbt v1 to v2

**Causes.** v2 rejects at parse time what v1 ignored or reported later: misspelled configs, unexpected YAML keys, undefined variables, macros, and generic tests, and `--models` or `-m` instead of `--select`. An unpinned install can pull in v2 unplanned. Some changes raise no error: seeds may load date-like text as timestamps, and `dbt build` runs every unit test first instead of in lineage order.

**Fixes.** Pin the major version in CI and production. Clear v1's deprecation warnings, run `dbt-autofix`, and on v1.12 try the v2 parser with `--use-v2-parser` before switching. Set `column_types` on seeds that must stay text. Both versions write compatible `v12` manifests, so build into a separate schema with v2, reconcile it against v1's output, then switch job by job.

### Symptom: a full `dbt run` takes too long

**Fixes.** Measure per-model timing from `run_results.json` and the warehouse; make the heaviest models incremental or materialize their expensive intermediates; build with selectors by domain or layer; in CI, use state-based selection (`state:modified+` with `--state` and deferral to production artifacts) instead of building everything.

### Symptom: tests pass but the numbers are wrong

**Cause.** Tests covered keys and nulls, not grain or business rules.

**Fixes.** Add uniqueness tests on the model's grain (often a combination of columns), relationship tests to dimensions, reconciliation tests against sources, and unit tests for tricky logic such as late data, nulls, and boundaries.

## 4. Design defaults

- **Layers by responsibility** — staging (one-to-one with sources: rename, cast, deduplicate), intermediate (reusable logic), marts (consumer-facing, contracted). Split models when grain, ownership, or materialization changes — not to satisfy a naming scheme.
- **Every model declares its grain** in its description and tests it with `unique` (on a combination of columns where needed) and `not_null`.
- **Incremental models** set `unique_key`, a deterministic deduplication of the batch, a lookback for late data, a deliberate `on_schema_change`, and target-scan limits on large tables. Test first run, rerun with no changes, updates, late data, duplicate keys, schema addition, and full refresh.
- **Contracts and model versions** on models other teams consume.
- **Snapshots** for type-2 history of mutable sources, with a stable `unique_key`, the right strategy, and an explicit `hard_deletes` choice.
- **CI** runs `dbt build` on modified models and their children against production state.
- **Orchestration** per domain or layer with selectors, surfacing test failures as failures ([orchestration.md](orchestration.md) §5).

## 5. Review checklist

- **P0** — incremental models without `unique_key` that rerun windows; `--full-refresh` of huge models in production without a plan; destructive pre- or post-hooks.
- **P1** — no grain test; incremental filters without a correction window; batches not deduplicated before `merge`; `on_schema_change` left implicit on published models; joins that can fan out with no test.
- **P2** — no contracts on cross-team models; heavy models materialized as views; macros generating hard-to-read SQL with no tests; no state-based CI.
- **P3** — naming, documentation, folder structure.

## 6. Facts

| Fact | Value | Source |
|---|---|---|
| dbt v2 packages | `dbt` (recommended) or `dbt-oss` (Apache 2.0); adapters ship with it | dbt v2 upgrade guide (2026-12-29) |
| dbt v2 adapters | Available: Snowflake, BigQuery, Databricks, Redshift, DuckDB (CLI only); preview: Spark; beta: ClickHouse. Check the current list | dbt supported data platforms (2026-12-29) |
| Incremental strategies | `append`, `merge`, `delete+insert`, `insert_overwrite`, `microbatch`; support differs per adapter | dbt incremental strategy docs |
| No `unique_key` | Most adapters behave append-only | dbt incremental models docs |
| `incremental_predicates` | Limits the scan of the existing table during the merge | dbt incremental models docs |
| Microbatch configs | `event_time` (required on the model and its direct parents), `batch_size` (hour/day/month/year, required), `lookback` (default 1), `begin`, `concurrent_batches` | dbt microbatch docs |
| Snapshot configs | `strategy` (`timestamp` or `check`), `unique_key`, `updated_at`, `check_cols`, `snapshot_meta_column_names`, `dbt_valid_to_current`, `hard_deletes` (`ignore`, `invalidate`, `new_record`) | dbt snapshots docs |
| Model contracts | `contract: {enforced: true}` requires every column's name and `data_type` | dbt model contracts docs |
