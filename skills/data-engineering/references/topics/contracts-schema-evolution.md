# Data contracts and schema evolution

Last verified: 2026-10-07 — Open Data Contract Standard releases (v3.2.0 published 2026-09-08; v3.1.0 before it), Confluent Schema Registry schema evolution and compatibility documentation, dbt model contracts. Treat a schema as a contract between the producer and every consumer (P016, G004).

## Contents

1. What a contract contains
2. Compatibility rules
3. Breaking and non-breaking changes
4. Enforcement points
5. Evolving a contract safely
6. Review checklist

## 1. What a contract contains

- **Ownership** — the producing team, an on-call route, and the support channel.
- **Grain and keys** — what a row means; primary and foreign keys.
- **Schema** — names, types, nullability, allowed values, units.
- **Semantics** — the business meaning of each column, including edge cases (refunds, test accounts, time zones).
- **Quality expectations** — the checks the producer guarantees (uniqueness, completeness, freshness).
- **Service levels** — freshness, availability, retention, support hours.
- **Classification** — personal or sensitive data, residency, permitted uses.
- **Change policy** — compatibility mode, versioning, deprecation notice period.

The Open Data Contract Standard (ODCS) is a vendor-neutral format for these; the bundled template is `assets/data-contract.odcs.yaml`, checked with `scripts/validate_contract.py`. Check which ODCS version your tooling expects — v3.2.0 is the latest release as of this verification.

## 2. Compatibility rules

Schema registries such as Confluent Schema Registry enforce compatibility between versions of an event schema:

| Mode | Guarantees | Typical use |
|---|---|---|
| `BACKWARD` (Confluent's default) | Consumers on the new schema can read data written with the previous schema | Upgrade consumers first |
| `FORWARD` | Consumers on the previous schema can read data written with the new schema | Upgrade producers first |
| `FULL` | Both, against the previous version | Independent upgrades |
| `*_TRANSITIVE` | The same guarantee against all earlier versions, not just the last | Long-retention topics where old data is replayed |
| `NONE` | No checks | Only for development |

For Protobuf, Confluent recommends `BACKWARD_TRANSITIVE`. Choose `*_TRANSITIVE` variants when consumers may replay data written under many old versions.

## 3. Breaking and non-breaking changes

| Change | Usually | Notes |
|---|---|---|
| Add a nullable column or optional field | Non-breaking | Consumers using `SELECT *` or strict decoders may still break |
| Add a required field without a default | Breaking for older data | Provide a default |
| Remove or rename a column | Breaking | Add the new one, dual-write, migrate consumers, deprecate, then remove |
| Narrow a type (`BIGINT` → `INT`, longer → shorter string) | Breaking | Values can overflow or truncate |
| Widen a type (`INT` → `BIGINT`) | Often compatible | Check every consumer's type mapping |
| Change meaning with the same schema (gross → net, UTC → local) | Breaking | The most dangerous kind: no tool detects it — version the column instead |
| Change grain | Breaking | Publish a new dataset |

## 4. Enforcement points

- **Producer CI** — schema diffs checked against the contract and the registry's compatibility mode before merge.
- **Ingestion** — records validated against the contract; violations quarantined with reasons.
- **Transformation** — model contracts (dbt `contract: {enforced: true}` requires every column's name and type) fail the build on drift.
- **Consumers** — contract tests that encode what each consumer relies on, run in the producer's CI (consumer-driven contracts) for high-value consumers.
- **Monitoring** — schema-change alerts on landed data even when ingestion tolerates new fields.

## 5. Evolving a contract safely

1. Propose the change with its compatibility classification and the affected consumers (from lineage).
2. For breaking changes, publish a new version or column alongside the old one; dual-write.
3. Announce a deprecation window; track consumers' migration.
4. Remove the old version only after consumers have moved and the window has passed.
5. Record the change in the contract's history.

## 6. Review checklist

- **P0** — breaking changes shipped without notice to consumers of production data; semantic changes reusing a column name.
- **P1** — published datasets without an owner, grain, or contract; registry compatibility set to `NONE` in production; renames or drops without a deprecation path.
- **P2** — no schema-diff check in producer CI; no lineage to find affected consumers; contracts that omit units or time zones.
- **P3** — contract formatting and documentation.
