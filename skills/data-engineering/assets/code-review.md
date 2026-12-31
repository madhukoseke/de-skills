# Review: {CHANGE_OR_PR}

- Disposition: Approve | Approve with comments | Request changes
- Reason: {One sentence}

## Findings

| Severity | Location | What is wrong | Evidence | Impact | Fix | Confidence |
|---|---|---|---|---|---|---|
| P0 / P1 / P2 / P3 | {file:line} | {Problem} | {Reasoning or breaking input} | {Who or what is affected} | {Concrete change} | {High / Medium / Low} |

Severity: **P0** data loss, security exposure, catastrophic production risk · **P1** incorrect results, serious reliability or scalability issues · **P2** performance, maintainability, operational weakness · **P3** readability, style, minor optimization.

## What's good

{Brief: what the author should keep doing.}

## Coverage

- Grain, keys, joins, nulls, time, precision
- Overwrites, deletes, idempotency, replay, backfills
- Secrets, personal data, permissions
- Retries, timeouts, error handling, partial failure
- Performance and cost
- Tests for the change and its edge cases
- Logging, metrics, alerts, configuration

## Evidence and gaps

{What was run or inspected, what wasn't (and why), assumptions, residual risk.}
