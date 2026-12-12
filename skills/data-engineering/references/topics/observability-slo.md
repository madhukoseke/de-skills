# Observability, SLIs and SLOs, alerting, lineage

Last verified: 2026-10-07 — practice here is engine-neutral; engine telemetry sources are listed in the `tech/` files (query history views, streaming metrics, orchestrator logs).

## Contents

1. The eight questions
2. Data SLIs and SLOs
3. What every run emits
4. Alerting that people trust
5. Lineage and impact analysis
6. Review checklist

## 1. The eight questions

Every production pipeline should answer, from emitted data rather than guesswork:

1. Did it run?
2. Did it finish on time?
3. Did it process the expected volume?
4. Is the data correct?
5. Is the data fresh?
6. Did the schema change?
7. What did it cost?
8. Where did the time go?

If one of these needs someone to open logs by hand, it is not observable yet.

## 2. Data SLIs and SLOs

| SLI | Definition | Example SLO |
|---|---|---|
| Freshness | Time since the newest event available to consumers | 95% of hours, `orders_mart` is less than 2 hours behind |
| Completeness / volume | Rows delivered versus expected (per partition) | Daily partitions within ±10% of the trailing same-weekday median |
| Correctness | Share of blocking data-quality checks passing per run | 99.5% of runs pass all blocking checks |
| Latency (streaming) | End-to-end time from event to availability | p95 under 60 seconds |
| Availability | Consumers can query the published table | 99.9% during business hours |

Agree SLOs with consumers (P001), publish them in the contract, and track error budgets: when a budget is burning, reliability work takes priority over features for that pipeline.

## 3. What every run emits

- Run identity: pipeline, run ID, code or contract version, processing window.
- Rows read, written, rejected, and quarantined per step; bytes processed.
- Start, end, and duration per step; queueing time where the platform reports it.
- Watermarks or the latest event time processed.
- Data-quality results as structured records.
- Cost attribution: tags or labels that let billing data be joined back to the pipeline.

Store these as data so dashboards, SLO calculations, and anomaly detection all read the same source.

## 4. Alerting that people trust

- Alert on symptoms consumers feel (freshness and correctness SLO burn), not on every internal failure that retries successfully.
- Every alert has an owner, a severity, and a runbook link that says what it means and what to check first (`assets/runbook.md`).
- Group related failures so one upstream outage produces one alert, not fifty.
- Review alerts regularly: remove those that never led to action, tighten those that fired too late.
- Few dashboards with a purpose — one per consumer-facing data product and one for platform health — beat many dashboards nobody opens.

## 5. Lineage and impact analysis

- Record, per run, which datasets were read and written (OpenLineage models this as run, job, and dataset events; many orchestrators and engines can emit it).
- Use lineage before changes (who consumes this column?) and during incidents (which downstream tables and dashboards are affected, and which runs must be replayed?).
- Column-level lineage matters most for contracts and for deleting personal data.

## 6. Review checklist

- **P0** — production pipelines whose failure nobody would notice until a consumer complains.
- **P1** — no freshness monitoring on consumer-facing tables; alerts without owners or runbooks; data-quality results not recorded.
- **P2** — alert noise (frequent non-actionable pages); no cost attribution; no lineage for impact analysis.
- **P3** — dashboard layout and naming.
