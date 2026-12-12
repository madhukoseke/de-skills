# Security, privacy, and governance

Last verified: 2026-10-07 — platform access-control features named here (BigQuery row-level access policies, policy tags, and data masking; Snowflake row access and masking policies; Databricks Unity Catalog row filters and column masks; Redshift row-level security and dynamic data masking; PostgreSQL row-level security policies) are documented by each vendor; check edition and version requirements before relying on one. This file's **Review checklist** is the security lens for reviews.

## Contents

1. Principles
2. Identity and access
3. Secrets
4. Sensitive data: classify, minimize, protect
5. Retention, deletion, and residency
6. Auditability and lineage
7. Review checklist (security lens)

## 1. Principles

- **Least privilege** (G007): each workload and person gets only the access its task needs, scoped to datasets, tables, columns, and rows.
- **Minimize exposure**: collect and copy less sensitive data; mask or tokenize it before it spreads to lower-trust environments.
- **Make access auditable**: who read or changed what, when, through which identity.
- **Prefer platform controls** (catalog permissions, masking and row policies) over ad-hoc filtered copies, which multiply the data you must protect.

## 2. Identity and access

- Workload identities (IAM roles, service accounts, managed identities, workload identity federation) instead of long-lived keys.
- Group- or role-based access (RBAC), with attribute-based rules (ABAC — for example, by data classification tag) where the platform supports them.
- **Row-level security** for multi-tenant or regional restrictions; **column-level security and masking** for sensitive attributes. Engines expose these as row access policies, row filters, column masks, masking policies, and policy tags.
- Separate production and non-production access; production write access only for pipelines and break-glass roles.
- Review access periodically and on team changes.

## 3. Secrets

- Credentials live in a secret manager (Secrets Manager, Secret Manager, Key Vault, Vault) or come from workload identity — never in code, notebooks, configuration files in version control, environment dumps, or logs.
- Rotate with overlap (old and new both valid) so rotation isn't an outage.
- Scan repositories and logs for leaked secrets; treat a leak as an incident: revoke first, then investigate.

## 4. Sensitive data: classify, minimize, protect

- **Classify** at ingestion (personal data, health data, payment data, confidential business data) and record it in the contract and catalog.
- **Minimize**: drop fields you don't need; aggregate or generalize early.
- **Protect** by purpose:
  - *Masking* — hide values from some readers while keeping the column usable (partial or full masks).
  - *Tokenization* — replace values with tokens that can be re-identified only through a controlled service; keeps joins possible.
  - *Hashing* — irreversible pseudonymization for joining (use keyed hashes for low-entropy values such as emails or phone numbers, which plain hashes don't protect).
  - *Encryption* — at rest and in transit everywhere; customer-managed keys where policy requires.
- Non-production environments use masked, sampled, or synthetic data — not production copies.

## 5. Retention, deletion, and residency

- Retention per dataset in the contract, enforced by lifecycle policies and partition expiry.
- Deletion requests (such as GDPR's right to erasure) must reach every copy: raw and curated tables, snapshots and time travel (within their windows), backups, extracts, caches, ML features, embeddings, and vector indexes. Keep a map from subject identifiers to the datasets that hold them.
- Residency: keep data, processing, and backups in permitted regions; check that cross-region replication, logs, and support access comply.

## 6. Auditability and lineage

- Enable and retain platform access logs; alert on unusual access to sensitive datasets.
- Lineage shows where sensitive columns flow, which is what deletion, impact analysis, and audits need.
- Record who approved access to sensitive data and why.

## 7. Review checklist (security lens)

Report each finding with severity, location, the exposure (what data, to whom), the fix, and confidence.

- **P0** — credentials, tokens, or keys in code, configuration, notebooks, or logs; personal or regulated data written to logs, public locations, or broadly shared tables; disabled encryption; access granted to everyone or to anonymous users; production data copied into non-production without masking.
- **P1** — long-lived keys where workload identity is available; broad roles (admin or owner) for pipelines; missing row or column controls on multi-tenant or sensitive tables; deletion processes that miss derived copies (features, embeddings, extracts); data stored or replicated outside permitted regions.
- **P2** — no access reviews; secrets without rotation; audit logs not retained or monitored; classification missing from contracts.
- **P3** — naming of roles and policies, documentation of access decisions.
