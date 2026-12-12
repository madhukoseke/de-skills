# Postmortem: {TITLE}

- Severity: {SEV} · Date: {YYYY-MM-DD} · Authors: {NAMES}
- Start / detect / mitigate / resolve (UTC): {TIMESTAMPS}
- Blameless: this document examines systems and decisions, not individuals.

## Impact

{What consumers experienced; data lost, delayed, incorrect, or exposed; SLO and error-budget impact; quantified scope (tables, partitions, rows, users, duration).}

## Timeline (UTC)

| Time | What happened | Evidence (run ID, log, deploy, query) |
|---|---|---|
| {HH:MM} | {Event} | {Link} |

## Trigger

{The event that started the incident.}

## Root cause

{The underlying mechanism that turned the trigger into an incident, with evidence and confidence.}

## Contributing factors

{Conditions that made it possible or worse — missing tests, guardrails, alerts, review gaps, design properties.}

## Detection gaps

{How it was detected, how long that took, and what would have caught it sooner.}

## Response gaps

{What slowed diagnosis or recovery: runbooks, access, tooling, ownership, communication.}

## Recovery

{How service and data were restored, including reconciliation results proving consumers got correct data.}

## Corrective and preventive actions

| Action | Type (prevent / detect / recover) | Owner | Due | How we'll verify |
|---|---|---|---|---|
| {Action} | {Type} | {Owner} | {Date} | {Test, metric, drill} |

## Why the system allowed this

{Answer it directly. "An engineer made a mistake" is never the end of the analysis: what let the mistake reach production and consumers?}
