# Production readiness review: {SYSTEM}

- Reviewer(s): {NAMES} · Date: {YYYY-MM-DD} · Verdict: Ready | Ready with conditions | Not ready

Mark each dimension **pass**, **gap**, or **n/a**, with evidence.

| Dimension | Status | Evidence | Gap and owner |
|---|---|---|---|
| Correctness (grain, keys, tests, reconciliation) | | | |
| Scalability (capacity estimate, 10× headroom) | | | |
| Reliability (failure modes handled) | | | |
| Idempotency (rerun yields the same result) | | | |
| Retry behavior (bounded, backoff, idempotent side effects) | | | |
| Recovery (restore and replay tested) | | | |
| Observability (the eight questions answerable) | | | |
| Data quality (blocking and warning checks, owners) | | | |
| Security (least privilege, secrets, classification) | | | |
| Cost (estimate, attribution, guardrails) | | | |
| Performance (meets SLO with margin) | | | |
| Schema evolution (contract, compatibility, deprecation) | | | |
| Backfills (bounded, isolated, reconciled) | | | |
| Deployment (CI, versioned, reversible) | | | |
| Rollback (code and data) | | | |
| Ownership (team, on-call, escalation) | | | |
| Documentation (README, contract, lineage) | | | |
| Runbooks (alerts mapped to actions) | | | |

## The 3 AM test

{If this fails at 3 AM and the original developer is unavailable, what happens? Who is paged, what do they read, and can they recover without help?}

## Conditions for launch

{Gaps that must close before production, with owners and dates.}
