# Data quality — is the produced data trustworthy?

Last verified: 2026-10-07 — data-quality practice is engine-neutral; engine-specific SQL comes from `scripts/dq_sql.py` and the warehouse files. A pipeline that ran is not a pipeline that produced trustworthy data.

## Contents

1. Dimensions and checks
2. Where to check
3. What to do when a check fails
4. Diagnosis by symptom
5. Anomaly detection without noise
6. Design defaults
7. Review checklist

## 1. Dimensions and checks

| Dimension | Example checks |
|---|---|
| Freshness | Max event or load timestamp within the SLO |
| Volume | Row count per partition within an expected band (versus the same weekday, or a trailing median) |
| Completeness | Null rate of required columns; expected partitions present |
| Uniqueness | No duplicate keys at the declared grain |
| Validity | Values in allowed sets or ranges; parseable formats |
| Referential integrity | Every foreign key has a matching dimension row (or an explicit unknown member) |
| Consistency | Totals reconcile across hops (source → landing → model); related metrics agree |
| Distribution | Share of each category, mean and percentiles within expected bands |
| Schema | Columns, types, and nullability match the contract |

`scripts/dq_sql.py` prints dialect-correct profiling, duplicate, freshness, volume, and reconciliation queries.

## 2. Where to check

- **At ingestion** — schema and validity against the contract; quarantine violations with a reason code.
- **Before publishing** — uniqueness at the grain, referential integrity, reconciliation to the source, volume bands. Block publication when these fail on consumer-facing tables.
- **After publishing** — freshness and distribution monitoring, because some problems only appear over time.

## 3. What to do when a check fails

Decide per check from consumer impact (G002), and write the decision down:

| Action | Use when |
|---|---|
| **Fail and block publication** | Wrong data would cause harm (finance, billing, regulatory, automated decisions) |
| **Quarantine and continue** | Bad rows are a small, isolatable share; consumers prefer fresh data with known exclusions |
| **Warn and continue** | Minor drift that needs attention but doesn't change decisions |
| **Degrade visibly** | Serve the last good version with a staleness notice instead of fresh wrong data |

A policy that stops every pipeline on every violation trains people to ignore or disable checks; a policy that only warns lets wrong data reach consumers. Tier the checks.

## 4. Diagnosis by symptom

### Symptom: a sudden null explosion in a column

**Discriminating checks.** Did the source change (renamed or retyped field, new nullable column)? Did a join stop matching (key type or format change, trailing spaces, case)? Did a parser fail silently?

**Fixes.** Contract checks at ingestion; match rate monitored on joins; fail parsing loudly into quarantine.

### Symptom: duplicates

**Causes.** Retries or replays of non-idempotent loads; CDC snapshot and stream overlap; fan-out joins; multiple sources sending the same entity.

**Fixes.** Idempotent writes; deterministic deduplication; uniqueness tests at the grain ([tech/sql.md](../tech/sql.md), [tech/batch-ingestion-cdc.md](../tech/batch-ingestion-cdc.md)).

### Symptom: missing partitions or days

**Causes.** A skipped or failed upstream run that didn't alert; a schedule change; timezone-shifted partition keys; a backfill that skipped a range.

**Fixes.** Expected-partition checks (every day present); freshness alerts; reconcile partition lists with the source.

### Symptom: data is late or stale

**Causes.** Upstream delays; sensors waiting without timeouts; consumer lag; a stuck incremental watermark.

**Fixes.** Freshness SLIs per table with owners; alerts on lag before the SLO breaks ([topics/observability-slo.md](observability-slo.md)).

### Symptom: totals look wrong but every row looks valid

**Causes.** Join fan-out or lost rows; grain mismatch; double counting across overlapping sources; unit or currency changes; timezone boundaries.

**Fixes.** Reconcile totals per hop; uniqueness at the grain; explicit units in the contract.

### Symptom: values truncated or rounded

**Causes.** String length limits with loader options that truncate instead of failing; decimal scale reduced in a cast or type mapping; floats used for exact amounts.

**Fixes.** Fail on overflow rather than truncate; map types explicitly in migrations; store money as decimal.

### Symptom: the distribution shifted

**Discriminating check.** Is it a real business change, a new source or segment, or a pipeline defect (a filter added, a default value introduced)? Compare by source, segment, and time.

## 5. Anomaly detection without noise

- Compare like with like: the same weekday or hour, or a trailing median, not yesterday alone.
- Use bands wide enough to ignore normal variation; alert on sustained deviation, not one point.
- Start with a few high-value checks on consumer-facing tables; every noisy alert spends trust.
- Record which alerts led to real fixes and prune the rest.

## 6. Design defaults

- Every published table declares its grain and has uniqueness, not-null, and freshness checks.
- Contracts at boundaries; quarantine with reason codes instead of silent drops.
- Reconciliation between hops for tables that feed money, compliance, or automated decisions.
- Check results stored as data (per run, per table) so trends and SLOs can be computed.
- Each check has an owner and a documented failure action.

## 7. Review checklist

- **P0** — silent drops of invalid records; publishing tables that failed blocking checks.
- **P1** — no uniqueness check at the grain of consumer-facing tables; no freshness monitoring; checks that run after consumers already read the data with no way to retract.
- **P2** — all checks set to the same severity; alerts without owners; no reconciliation for financial data.
- **P3** — check naming, documentation of thresholds.
