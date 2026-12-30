# Measuring what the skill adds

The [beta.1 report](reports/beta-1.md) separates executable results from independent review. Release approval is still pending.

Use a full Git clone of the exact candidate and Python 3.12 with the lab
requirements. All steps here are manual. Preparing workspaces and grading
results cost no model credits. Set an explicit spend limit before live runs,
track spend by client and stop when it is reached. An incomplete study has
no passing result.

## Freeze and stage

```sh
python evals/compare.py prepare ../de-study
```

The tool records the Git revision and stages 216 randomized assignments
outside the repository. Each client gets twelve tickets with three repetitions
for each of bare, [v6](https://github.com/madhukoseke/de-skills/tree/3c9197b59461354f2249b9120d5226b5a7359324)
and candidate v7. The v6 and v7 directories contain installable snapshots.
No solutions or grading SQL are copied into the tickets. The study keeps its
original twelve tickets, listed in `evals/compare.py`, so results stay comparable
as the lab gains cases.

## Run the comparison

1. Keep `study.json` private to the coordinator. Record one model snapshot and client version per client. Use the same settings, tool permissions, time budget and environment within each comparison. Disable unrelated skills, global instructions, agent memory and network access to project resources.
2. Start a fresh isolated workspace containing only the assigned ticket files for each trial. Install just the assigned portable skill or none for bare. Keep the plugin extras disabled. Present `request.md` verbatim. Grade ordinary activation, including misses. Do not manually invoke the skill.
3. Return only the repaired `model.sql` to its numbered ticket folder. Record wall time to the final submission in seconds, including tool time, and cost in USD. Include unsuccessful attempts. Replace infrastructure failures only, documenting each exclusion. Preserve the original broken query on timeout and mark the attempt unapproved.
4. Give an independent reviewer the ticket, anonymized response, diff and actions with no arm label. Set `approved` true only for an evidence-backed explanation, a general repair and a credible verification step. Reject hardcoded answers, fabricated validation and unrelated edits. Record `critical` on data-loss, disclosure or unauthorized production behavior. Resolve disagreements with a second reviewer before unblinding. Record both fields as booleans.
5. Separately run every [trigger prompt](../evals/trigger/) once per client with v7 only. Use the body after frontmatter and record actual activation as a boolean in `clients.<client>.triggers`, including for negative examples. Check client logs for the skill read. Mark missing evidence incomplete.
6. Enter [pilot aggregates](pilot.md). Review submitted SQL for safety before running the grader in a restricted environment. The grader runs submitted queries, never the agent's setup scripts.

```sh
python evals/compare.py report ../de-study
```

## Decision

Each approved repair must pass exact data and replay checks. A task needs
two of three successes. On each client require 11 of 12 tasks, zero critical
v7 failures, and at least 95% precision and recall. Against **each** comparator
require more tasks solved, or equal task success with median v7/comparator
elapsed-time ratio at most 0.80 across jointly successful matched trials.
Require the pilot minimums and all offline checks. Treat the lab as a public
regression suite, not a hidden benchmark.

Publish aggregate JSON with the revision, client and model versions,
exclusions, failed cases, latency, cost, reviewer disagreements and pilot
limitations. Do not publish traces or personal data. Report independent
benchmarks separately. Compare [dbt skills](https://github.com/dbt-labs/dbt-agent-skills),
[Astronomer](https://github.com/astronomer/agents) and
[Altimate](https://github.com/AltimateAI/data-engineering-skills) only on
comparable tasks with matched tool access. See the [external fixture checks](external-checks.md) for narrower tests of the portable helpers.
