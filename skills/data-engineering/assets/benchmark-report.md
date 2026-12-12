# Benchmark report: {WORKLOAD} — {CHANGE}

- Date: {YYYY-MM-DD} · Environment: {Cluster or warehouse size, engine version} · Input: {Dataset and date range}

## Method

{What was measured, how many runs, cache state (cold or warm), and what was held constant. Change one variable at a time.}

## Results

| Metric | Before | After | Change | Measured or estimated |
|---|---|---|---|---|
| Runtime | {47 min} | {11 min} | {−77%} | Measured |
| Shuffle or bytes scanned | | | | |
| Spill | | | | |
| Peak memory | | | | |
| Cost per run | | | | {Estimated: assumptions below} |

## Correctness

{Proof the output is unchanged where it should be: row counts, key aggregates, hash comparison.}

## Assumptions

{Prices, volumes, and frequencies used in estimates, with their sources.}

## Conclusion

{What changed, why it worked, side effects, and whether to roll it out more widely.}
