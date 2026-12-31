# Data modeling — grain, facts, dimensions, history, and serving

Last verified: 2026-10-07 — modeling practice is engine-neutral; SQL patterns are in [tech/sql.md](../tech/sql.md) and dbt specifics in [tech/dbt.md](../tech/dbt.md). Never design a table without stating its grain.

## Contents

1. Grain first
2. Dimensional modeling
3. History: slowly changing dimensions
4. Data Vault
5. Wide tables, event models, and normalized models
6. Semantic layers and metrics
7. Choosing an approach
8. Review checklist

## 1. Grain first

The grain is what one row represents: "one row per order line", "one row per customer per day". It determines the keys, how joins behave, and how totals add up (P015).

- Write the grain in the model's description and test it with a uniqueness check on the columns that define it.
- Never mix grains in one table (order-level and line-level amounts side by side invite double counting).
- Join only at compatible grains, or aggregate first.

## 2. Dimensional modeling

- **Facts** record measurable events or states at a declared grain:
  - *Transaction facts* — one row per event (an order line, a payment).
  - *Periodic snapshot facts* — one row per entity per period (account balance per day).
  - *Accumulating snapshot facts* — one row per process instance, updated as milestones occur (order placed, shipped, delivered).
  - *Factless facts* — events with no measures (attendance, eligibility).
- **Dimensions** describe the who, what, where, and when, with **surrogate keys** decoupled from source keys so history and multiple sources can be handled.
- **Conformed dimensions** (one customer, one date, one product dimension shared across facts) make metrics comparable across subject areas.
- **Unknown members** (a "not yet known" row in each dimension) keep facts loadable when a dimension row arrives late; update the fact's key when the real row lands.
- **Bridge tables** model many-to-many relationships (accounts with several owners) without fanning out facts.

## 3. History: slowly changing dimensions

| Type | Behavior | Use when |
|---|---|---|
| 0 | Never changes | Original values that must stay fixed (signup date) |
| 1 | Overwrite | Corrections, or when history doesn't matter |
| 2 | New row per change, with validity range and current flag | History matters for reporting "as it was" |
| 3 | Previous value in an extra column | Only one prior value matters |
| 6 | Type 2 rows plus a type 1 "current" attribute | Both "as it was" and "as it is now" reporting |

Type 2 essentials: validity on half-open intervals (`valid_from` inclusive, `valid_to` exclusive) with a far-future `valid_to` on current rows; facts joined as of the event time ([tech/sql.md](../tech/sql.md) patterns); a uniqueness test on `(natural key, valid_from)`; and a test that intervals don't overlap. In dbt, snapshots implement type 2.

## 4. Data Vault

Hubs (business keys), links (relationships), and satellites (descriptive attributes with load timestamps and record sources).

- *Best when:* many sources feed the same entities, auditability of every change and its source is required, and sources change often.
- *Tradeoff:* queries are join-heavy, so consumers need dimensional or wide marts on top; more tables to operate.
- *Avoid when:* a few stable sources and a small team — a well-tested dimensional model is simpler.

## 5. Wide tables, event models, and normalized models

- **Wide (one big) tables** — facts denormalized with dimension attributes. Columnar engines scan only the columns used, so wide tables perform well for BI. Tradeoffs: attribute changes require rebuilding history; duplication across tables.
- **Event models** — append-only immutable events, with current state derived by aggregation or windowing. Natural for streaming and auditability; requires deduplication and ordering rules.
- **Normalized (3NF)** — right for operational sources and for integrating many sources before modeling for consumption; awkward for analytics directly.
- **Lakehouse layers** — raw, cleaned, and curated tables; curated tables still follow one of the models above.

## 6. Semantic layers and metrics

Define each metric once — numerator, denominator, filters, grain, time logic — in a semantic layer or a single curated model, and point every dashboard at that definition. A metric whose definition varies across dashboards is a governance bug, not a reporting quirk.

## 7. Choosing an approach

| Situation | Prefer |
|---|---|
| BI on a few well-understood subject areas | Dimensional model with conformed dimensions |
| Many changing sources, strict audit requirements | Data Vault core with dimensional marts |
| Small team, columnar warehouse, dashboard performance first | Wide tables built from a tested core model |
| Real-time features and audit trails | Event models with derived state |
| Machine-learning features | Point-in-time-correct feature tables ([topics/ml-ai-data.md](ml-ai-data.md)) |

## 8. Review checklist

- **P0** — models that silently drop or duplicate facts when dimensions are late or duplicated.
- **P1** — undeclared grain; mixed grains in one table; type 2 dimensions joined without validity conditions; overlapping validity intervals; metrics defined differently in several places.
- **P2** — natural keys used where sources can collide; no unknown members for late dimensions; many-to-many joins without bridges.
- **P3** — naming conventions, column documentation.
