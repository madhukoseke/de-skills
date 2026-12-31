# Data Engineering Skill

**Find where the numbers went wrong. Prove the fix. Catch it next time.**

A free, open source [Agent Skill](https://agentskills.io/specification) for Claude Code and Codex. It reads your local SQL, dbt artifacts, pipeline logs and diffs, then finds a failure, reviews a change, or makes a repair with tests.

```sh
npx skills add madhukoseke/de-skills --skill data-engineering
```

Start a new session and ask: “Our daily orders dropped by 3%. Trace the first discrepancy in the local models.”

**v7.0.0-beta.2** · [Try the lab](#try-the-failure-lab) · [What we measured](#what-we-measured) · [Other installs](#other-ways-to-install) · [Coverage](docs/coverage.md) · [Contribute a case](CONTRIBUTING.md)

## Try the Failure Lab

> Airflow succeeded. Finance sees 3% fewer orders. Where did they go?

You need Python 3.12 and [uv](https://docs.astral.sh/uv/). No account, API key or warehouse. The first run downloads DuckDB.

```sh
git clone https://github.com/madhukoseke/de-skills.git
cd de-skills
uv run --no-project --python 3.12 --with duckdb==1.5.6 lab/run.py
```

| Local check | Published orders | Missing customer segments |
| --- | ---: | ---: |
| Original join | 970 / 1,000 | 0 |
| Repaired model | 1,000 / 1,000 | 30 |
| Same interval replayed | 1,000 / 1,000 | 30 |
| After the CRM update | 1,000 / 1,000 | 0 |

An inner join dropped orders placed before the customer snapshot arrived. The fix keeps the order and leaves its segment unknown until enrichment catches up. [Inspect the synthetic Airflow log](lab/cases/missing-orders/airflow.log.txt), [read the failing model](lab/dbt/models/fct_orders.sql) or [run the dbt regression](lab/README.md).

Add `all` to the last command to try the other thirteen cases, including a retry that duplicates payments and an old delete that removes a newer row.

## What we measured

This is a beta. It has not yet shown that it repairs SQL better than the same model without it.

| Question | With the skill | Without it |
| --- | --- | --- |
| Do the answers hold up? 34 scenarios, scored by a model | 0.98 | 0.88 |
| Does the repaired SQL pass? 72 trials on 12 lab cases | 72 of 72 | 72 of 72 |
| How long did those repairs take? | 4% longer in Claude Code, 11% longer in Codex | — |
| Does it load by itself on a relevant request? | 60 of 60 sessions in Claude Code. In Codex, 58 of 60 with [one setting changed](#use-it-on-a-working-day) and 45 of 67 without it | — |

- The 34 scenarios ran on a version from before the beta, and Sonnet 5.5 both answered and scored them. The largest gains were in documents, incidents and teaching. [Full results](evals/README.md#results-so-far).
- The repair figures are for beta.1. Claude Code never opened the skill during its 36 repairs, so its half of that row compares the model with itself. [Full report](docs/reports/beta-1.md).
- The loading figures out of 60 are for this version, on 20 prompts we wrote ourselves and had not tuned on. It also loaded on some unrelated requests: 3 of 60 sessions in Claude Code and 7 of 60 in Codex, mostly questions about an app's database. [Full report](docs/reports/beta-2.md).
- Nobody outside the project has completed the [two-week pilot](docs/pilot.md) yet.

## Other ways to install

The command above asks which clients to install for. To choose them up front, add `-a claude-code`, `-a codex` or both. To install by hand, copy [the core directory](skills/data-engineering/) into `.claude/skills/` for Claude Code or `.agents/skills/` for Codex. Install one copy per client.

For the Claude Code plugin, which adds reviewer agents and four explicit commands, run these inside Claude Code.

```text
/plugin marketplace add madhukoseke/de-skills
/plugin install data-engineering@data-engineering-skills
```

[Upgrading from v4 or v6](docs/migration-v7.md)

## Use it on a working day

If the skill does not load by itself, name it. Start with `$data-engineering` in Codex or `/data-engineering` in Claude Code for a standalone install.

**In Codex, name it every time or change one setting.** Since version 0.176.0, Codex tells the model only a skill's name, so it often misses SQL, Kafka or Spark questions. To [show descriptions again](https://learn.chatgpt.com/docs/build-skills.md), add this to `~/.codex/config.toml` and restart Codex. It applies to all your skills.

```toml
[features]
omit_skill_descriptions = false
```

| Task | Try this |
| --- | --- |
| Wrong data | “Our daily orders dropped by 3%. Trace the first discrepancy in the local models and run results. Give me the smallest query to confirm it.” |
| Failed job | “Here are yesterday's task logs. Identify the first failure and affected partitions. Is a retry safe?” |
| Risky PR | “Review this branch for dropped rows, duplicate keys and unsafe overwrites. Show a counterexample for each serious finding.” |
| Repair | “Fix the model locally, add a regression test and run the same window twice. Show the before and after.” |

The skill starts with local evidence. It proposes fixes during diagnosis and changes files when asked. It needs separate authorization for live operations. Scripts print results locally. Your agent's normal context and data settings still apply.

The Claude plugin adds `/data-engineering:incident`, `/data-engineering:review`, `/data-engineering:health-check` and `/data-engineering:learn`. The same decision guides are available in the portable core.

## Take part

[Join the two-week pilot](docs/pilot.md) with your team. Keep a private tally of first checks, verified repairs and misleading or unsafe suggestions.

[Bring a broken pipeline](.github/ISSUE_TEMPLATE/broken_pipeline.yml), [see the roadmap](ROADMAP.md) or read [the changelog](CHANGELOG.md). Contributors are credited in release notes with their consent.

[Apache-2.0](LICENSE) · [Retained MIT terms](LICENSE-MIT) · [Attribution](NOTICE) · [Report a security issue](SECURITY.md)
