# Capacity plan: {SYSTEM}

- Date: {YYYY-MM-DD} · Owner: {TEAM}

## Inputs

| Input | Value | Source |
|---|---|---|
| Records per day | {N} | {Measured / forecast} |
| Average record size (logical bytes) | {N} | {Measured} |
| Peak ÷ average | {N} | {Measured} |
| Headroom | {Fraction} | {Policy} |
| Retention | {Days} | {Contract} |
| Known limits | {Partitions × per-partition capacity, measured throughput, batch window} | {Platform docs, benchmarks} |

## Projection

Paste the output of `scripts/estimate_capacity.py` with these inputs:

| Scale | Peak MiB/s | Physical GiB/day | Retained | What breaks first |
|---|---|---|---|---|
| 1× | | | | |
| 10× | | | | |
| 100× | | | | |
| 1000× | | | | |

## Plan

{When to act (trigger metric and threshold), what changes at each step, and the lead time each change needs.}

## Assumptions and sensitivity

{Which input, if wrong, changes the plan most; how it will be re-measured.}
