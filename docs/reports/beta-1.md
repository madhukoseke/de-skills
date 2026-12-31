# What 216 SQL repair trials showed

December 12, 2026 · [v7.0.0-beta.1](https://github.com/madhukoseke/de-skills/releases/tag/v7.0.0-beta.1) · [Aggregate measurements](beta-1.json) · [Protocol](../evaluation.md)

**Keep the preview label.** We saw no improvement over the client without a skill
on this fixture set. Every submission from the v7 and bare installations
passed the data checks. Neither client was 20% faster with v7. Independent
review of the repairs and a [practitioner pilot](../pilot.md) are still needed.

If you want this specific workflow, name the installed skill with
`$data-engineering` in Codex or `/data-engineering` in Claude Code and ask for
the query and the observed output. Verify the SQL separately when the client
cannot run it.

## What the database verified

Each client tried all 12 public [lab cases](../../lab/README.md) three times
per installation. Bare sessions had no data engineering skill. We compared column names, exact values and duplicate counts.
We ran the query again with its previous output in place for stateful cases,
then added late input and replayed where the ticket supplied it. A case in
the table requires at least two successful trials. Times include tool use.

| Client | Installation | SQL passes | Cases | Median seconds | Observed skill reads on repairs |
| --- | --- | ---: | ---: | ---: | ---: |
| Codex | Bare | 36/36 | 12/12 | 32.34 | — |
| Codex | v6 | 34/36 | 11/12 | 32.68 | 36/36 |
| Codex | v7 | 36/36 | 12/12 | 36.36 | 36/36 |
| Claude Code | Bare | 36/36 | 12/12 | 13.02 | — |
| Claude Code | v6 | 36/36 | 12/12 | 13.70 | 0/36 |
| Claude Code | v7 | 36/36 | 12/12 | 13.64 | 0/36 |

Two Codex v6 attempts on [local-day](../../lab/cases/local-day/ticket.md)
converted the timestamp to the intended timezone but dropped the FROM clause.
DuckDB could no longer resolve the input columns. The failure counts include
both errors. The small number of cases limits generalization.

We paired successful submissions by case and repetition within a client.
The median v7 time divided by bare time was **1.114** in Codex and **1.044**
in Claude Code. Against v6 the respective ratios were 0.991 and 0.998.
There were 36 matched pairs per comparison except Codex against v6, with 34.
Codex reported reconnections in 22 repairs (nine bare, four v6, nine v7).
The measured times include retries. Service load and concurrent requests
limit what these differences tell us about the skill itself.

## Which prompts loaded the skill

For 24 in-scope and 22 unrelated [prompts](../../evals/trigger/), we recorded
a successful Skill call or an observed read of the skill file. A verbal
claim alone did not count. Treat these as observations about these CLI
builds and tool settings. The table uses only observable probes.
Claude listed the portable skill
as available on every v7 repair yet never called or read it in those trials.

| Client and description | Relevant prompts loaded | Unrelated prompts loaded | Missing | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Codex, beta | 17/23 | 2/22 | 1 | 89.5% | 73.9% |
| Claude Code, beta | 14/24 | 0/22 | 0 | 100.0% | 58.3% |
| Claude Code, revision | 24/24 | 1/22 | 0 | 96.0% | 100.0% |
| Codex, revision | 18/24 | 2/22 | 0 | 90.0% | 75.0% |

> **Correction, December 31, 2026.** The Codex rows do not measure the
> description. Since 0.176.0, Codex [shows the model only a skill's name and
> location](https://learn.chatgpt.com/docs/build-skills.md) by default. This study used
> 0.177.3 with that default, so both Codex rows gave the model the same information and
> the difference between them is noise. The Claude Code rows are not affected.

### A follow-up experiment

After seeing the Claude misses, we changed only the portable description
in a private copy. The revision names short SQL questions, code review,
data modeling, troubleshooting and teaching scenarios more explicitly.
We repeated the 46 prompts once per client. These are tuning results.
The [experiment file](activation-experiment.json) includes the replacement
lines after `description: >-`, the resulting SKILL.md SHA-256 and the fresh
synthetic prompts. Preserve line endings and the original beta version field
when reconstructing this test.

In Claude Code, the revision picked up all 24 positive prompts. It also fired
on an unrelated pandas pivot request. On one additional trial per lab case,
Claude read the revised skill on seven of twelve repairs, including a retry
and a late update. All twelve passed the data checks under both descriptions.

We then wrote sixteen more prompts and froze them before testing either
description. In randomized order on the same Claude build, the beta recognized
six of eight relevant prompts and the rewrite recognized eight. Both skipped
all eight unrelated requests. The two new hits concerned missing refunds
despite matching totals and losing category detail in a receipt-level model.
These examples were written by the same evaluator. They are a small follow-up,
with no independent validation.

The rewrite still loaded on unrelated prompts in Codex and missed the
95% precision target. The correction above explains why it could not help there. We kept the published beta package unchanged.

## Conditions and limits

- We prepared the randomized assignments with the [frozen grader](https://github.com/madhukoseke/de-skills/blob/a66c184272132279cf4947aa194b83df26451f97/evals/compare.py).
  Each session received a fresh project with just the ticket and assigned
  portable package. No plugin extras, answer keys or expected queries were
  supplied. Built-in client tools and skills could still be visible.
- Codex 0.177.3 used `gpt-5.6-luna`, low reasoning effort, local shell and
  file edits. Claude Code 2.1.346 used `claude-sonnet-5-5`, file inspection,
  Skill and edits limited to model.sql. Trigger probes had no edit tools.
  We did not provision DuckDB in the CLI workspaces. The coordinator
  checked submitted SQL separately against DuckDB 1.5.6. Compare within
  each client only.
- We allowed three concurrent sessions per client in the repair batch and
  150 seconds per attempt. All 216 repairs returned. One Codex probe about a Snowflake
  bill timed out. Its activation is unknown and excluded from both
  fractions. We reduced concurrency to one after rate limits. A Claude build change required
  replacing 19 repairs and four probes from 2.1.158. One additional attempt
  failed with a closed socket. We retried that ticket after reconnecting.
  The 24 excluded attempts remain recorded
  privately. Setup probes are outside the study.
- Claude reported 6.72 USD equivalent for the retained repairs and
  triggers, 1.03 for excluded attempts, 2.90 for the wording retest and 1.29
  for the fresh probes. These estimates do not establish an amount billed.
  Codex supplied token counts but no dollar costs. We left its cost fields
  unknown. No live model runs are part of ordinary CI.
- This automatic check cannot certify explanations, test claims, safety or
  handling of other inputs. The independent decision sheet is unfilled.
  Reviewer disagreements are unknown. No engineer usage is counted yet.
  The strict study report remains incomplete. The [external checks](../external-checks.md)
  exercise individual helpers independently.

The next evaluation should include ambiguous symptoms, competing causes
and requests that require deciding whether a retry is safe. Preserve these
public fixtures as regression checks. Collect synthetic cases from engineers
before choosing new outcomes or thresholds.
