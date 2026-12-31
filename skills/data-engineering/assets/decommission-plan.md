# Decommission plan: {SYSTEM_OR_DATASET}

## Decision and evidence

{Why retirement is safe, the replacement (if any), usage and lineage evidence, owner and approver.}

## Consumer exit

| Consumer | Owner | Replacement or action | Validation | Deadline |
|---|---|---|---|---|
| {Consumer} | {Owner} | {Action} | {Evidence} | {Date} |

## Retention and legal obligations

{Archive, retention, legal hold, deletion, audit, export, and restore requirements.}

## Shutdown sequence

1. Announce deprecation and block new consumers.
2. Confirm zero required reads and writes, and complete reconciliation of the replacement.
3. Disable producers and schedules, then consumer endpoints.
4. Revoke access and credentials; remove alerts after the observation window.
5. Archive or delete data and infrastructure according to policy.
6. Verify billing, catalog, lineage, DNS and routes, and documentation no longer reference it.

## Rollback window

{How to re-enable or switch back, which artifacts and data are retained, when that window expires, and which step is irreversible.}
