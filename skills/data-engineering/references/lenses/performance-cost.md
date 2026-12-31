# Lens: performance and cost

Every optimization answers two questions: is it faster, and what does it do to the bill? A change that speeds a query up by scanning more, or saves money by breaking an SLA, is not an improvement until the tradeoff is stated.

## Data moved

- **Scans** — pruning on partition or cluster columns; projection (no `SELECT *` at boundaries); filters that push down (no functions wrapped around partition columns, no UDFs in predicates).
- **Shuffles** — how many exchanges; join strategies; aggregating before joining; skew.
- **Network** — cross-region or cross-cloud egress; repeated extracts of the same data.

## Compute

- Right-sized clusters and warehouses; auto-suspend or auto-terminate; autoscaling bounds; idle time; spot or preemptible capacity where interruptions are safe.
- Concurrency: queueing versus scaling; isolating heavy batch work from interactive BI.

## Repeated work

Full reloads where incremental processing would do; intermediates recomputed by several jobs; dashboards querying raw tables every few minutes; missing materialization or result caching (each trades freshness for cost).

## Storage

File layout (too small or too large); compaction; table-format maintenance; retention and lifecycle policies; duplicated copies; the cost of long time-travel and snapshot retention.

## The engine's cost model

- **Billed by bytes scanned** — pruning and projection save money directly.
- **Billed by capacity (slots, credits, warehouse time)** — fewer, shorter, well-sized jobs and idle shutdown save money.
- **Billed by cluster time** — utilization and shutdown save money.

Optimizing for the wrong model saves nothing; check which one applies, and how the account is actually billed, before estimating.

## Estimate format

Current cost · proposed cost · expected savings · assumptions (volumes, frequencies, and prices fetched from the provider's current price list — never from memory). Mark estimates as estimates, and prefer a measured before-and-after.

## Report each finding as

Severity · location · evidence (plan, profile, bytes scanned, runtime) · effect on time and cost · fix · how to measure the improvement · tradeoffs (freshness, complexity) · confidence.
