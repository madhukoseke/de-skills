# RFC: {TITLE}

- Author(s): {NAMES} · Reviewers: {NAMES} · Status: Draft | In review | Approved
- Date: {YYYY-MM-DD}

## Problem

{What is broken or missing, for whom, and the evidence.}

## Goals and non-goals

- Goals: {Measurable outcomes}
- Non-goals: {Deliberate exclusions}

## Requirements

| Requirement | Target | Source |
|---|---|---|
| Freshness / latency | {Target} | {Consumer} |
| Volume and growth | {Rows or bytes per day, peak, growth} | {Evidence} |
| Correctness | {Exactness, deduplication, late data} | {Consumer} |
| Recovery | {RPO, RTO, replay horizon} | {Policy} |
| Security and compliance | {Classification, residency, deletion} | {Policy} |
| Assumptions | {Labeled assumptions and which would change the design} | — |

## Proposal

{Architecture diagram and data flow, including failure handling and the publication boundary.}

| Stage | What it adds | Trigger to adopt |
|---|---|---|
| MVP | {Fastest correct version} | Now |
| Production | {Reliability, contracts, observability, ownership} | Before consumers depend on it |
| Scale | {Changes for 10–100×} | {Measured trigger} |

## Alternatives

| Option | Advantages | Disadvantages | Operational burden | Cost model | Best when | Avoid when |
|---|---|---|---|---|---|---|
| {Option} | | | | | | |

## Failure analysis

| Failure | Behavior | Data impact | Detection | Recovery |
|---|---|---|---|---|
| {Worker dies mid-write} | | | | |

## Scale analysis

{Output of `scripts/estimate_capacity.py` at 1×, 10×, 100×; the first component to break and the upgrade path.}

## Rollout, risks, and open questions

{Phases, reconciliation gates, rollback, top risks with owners, open questions.}
