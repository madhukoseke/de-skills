# Cost engineering and FinOps for data platforms

Last verified: 2026-10-07 — billing models are verified in the engine files (BigQuery on-demand and capacity pricing; Snowflake credits with per-second billing and a 60-second minimum per resume; Databricks DBUs; Athena per-TB scanned with a 10 MB minimum per query). Prices are never stated here; fetch current prices from the provider.

## Contents

1. Cost as a requirement
2. Know the billing model
3. Where data platforms waste money
4. Estimating and proving savings
5. Governance
6. Review checklist

## 1. Cost as a requirement

Treat cost like latency: estimate it before building, measure it after, and attribute it to owners (P005). Useful unit costs: per pipeline run, per TB processed, per dashboard, per consumer team. FinOps practice cycles through informing (visibility and attribution), optimizing (acting on the biggest drivers), and operating (budgets, policies, and continuous review).

## 2. Know the billing model

| Model | Example | What saves money |
|---|---|---|
| Bytes scanned | BigQuery on-demand; Athena | Pruning, projection, columnar formats, materializing what's read repeatedly |
| Capacity over time | BigQuery editions (slots); Snowflake credits; Databricks DBUs | Short runtimes, right-sized compute, auto-suspend or auto-stop, workload isolation |
| Cluster time | EMR, Dataproc, self-managed Spark | Utilization, auto-termination, autoscaling bounds, spot for interruptible work |
| Storage | All platforms | Retention and lifecycle policies, compaction, avoiding duplicate copies, time-travel windows sized deliberately |
| Requests and transfer | Object stores, cross-region and NAT traffic | Fewer, larger files; co-located compute and storage; private endpoints |

Optimizing for the wrong model saves nothing: shrinking bytes scanned doesn't lower a slot reservation's bill, and a bigger warehouse that halves runtime costs the same.

## 3. Where data platforms waste money

- Compute left running: warehouses whose auto-suspend exceeds the gaps between queries, clusters without auto-termination, always-on environments for occasional work.
- Unnecessary scans: unpruned queries, `SELECT *`, dashboards querying raw tables every few minutes.
- Full reloads and repeated transformations where incremental processing would do.
- Excessive shuffles and data movement; cross-region or NAT-routed transfer.
- Small files inflating request and planning costs.
- Oversized compute chosen by default rather than measurement.
- Storage that is never cleaned: stale copies, unbounded retention, long time-travel windows on churny tables.
- Streaming where batch would meet the SLO.

## 4. Estimating and proving savings

Present an estimate as:

| | Value | Basis |
|---|---|---|
| Current cost | measured from billing or usage views | period and scope |
| Proposed cost | modeled | the change and its expected effect on the billed quantity |
| Expected savings | difference | ranges, not false precision |
| Assumptions | volumes, frequencies, current list or contracted prices | what would change the answer |

Then prove it: measure the billed quantity (bytes, credits, slot-hours, DBUs) before and after on comparable periods, and record it in `assets/benchmark-report.md`. Check that the saving didn't move cost elsewhere or break an SLO.

## 5. Governance

- Tags or labels on every resource and query, mapped to teams and pipelines.
- Budgets and anomaly alerts per team; hard guardrails where available (maximum bytes billed, workgroup scan limits, resource monitors).
- A regular review of the top cost drivers with their owners.
- Commitments or reservations only for steady, measured baselines.

## 6. Review checklist

- **P0** — none by default; cost failures are rarely data loss, but runaway jobs without limits can be severe — treat unbounded spend paths (no budgets, no scan limits, auto-scaling without caps) as P1 or higher.
- **P1** — compute that never suspends; dashboards on raw tables; full reloads of large tables without justification; no cost attribution.
- **P2** — sizes chosen by default; no lifecycle policies; small files at scale.
- **P3** — tagging inconsistencies.
