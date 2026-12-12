# Data Engineering Skill

**Find where the numbers went wrong. Prove the fix. Catch it next time.**

One portable [Agent Skill](https://agentskills.io/specification) for Codex and Claude Code. It reads local SQL, dbt artifacts, pipeline logs and diffs. Ask it to diagnose a failure, review a change or implement a repair with tests.

**v7.0.0-beta.1** · [Try the lab](#try-the-failure-lab) · [Install](#install) · [Coverage](docs/coverage.md) · [Contribute a case](CONTRIBUTING.md) · [Join the pilot](docs/pilot.md) · [Evaluation protocol](docs/evaluation.md)

## Try the Failure Lab

> Airflow succeeded. Finance sees 3% fewer orders. Where did they go?

Start with Python 3.12 and [uv](https://docs.astral.sh/uv/). No account, API key or warehouse is needed. The first run downloads local dependencies.

```sh
git clone --branch v7.0.0-beta.1 https://github.com/madhukoseke/de-skills.git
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

Try the other eleven cases, including a retry that duplicates payments and a revenue discrepancy invisible to row counts.

```sh
uv run --no-project --python 3.12 --with duckdb==1.5.6 lab/run.py all
```

## Install

From your own data project, point the installer at the preview checkout above. This command selects the portable skill for both clients. Omit the second agent flag if you only use Codex.

```sh
npx skills add /path/to/de-skills --skill data-engineering -a codex -a claude-code
```

Choose one installation per client. For a manual project install, copy [the core directory](skills/data-engineering/) into `.agents/skills/` for Codex or `.claude/skills/` for Claude Code. Start a new session. [Upgrading from v4 or v6](docs/migration-v7.md).

For the Claude Code plugin with reviewer agents and four explicit commands, launch from this checkout with `claude --plugin-dir .` or run these commands inside Claude Code from the preview checkout.

```text
/plugin marketplace add .
/plugin install data-engineering@data-engineering-skills
```

## Use it on a working day

For a short SQL question, name the skill explicitly. Start with `$data-engineering` in Codex or `/data-engineering` in Claude Code for a standalone install. Plain-language requests can work, but both clients sometimes skipped the skill in [our tests](docs/reports/beta-1.md).

| Task | Try this |
| --- | --- |
| Wrong data | “Our daily orders dropped by 3%. Trace the first discrepancy in the local models and run results. Give me the smallest query to confirm it.” |
| Failed job | “Here are yesterday's task logs. Identify the first failure and affected partitions. Is a retry safe?” |
| Risky PR | “Review this branch for dropped rows, duplicate keys and unsafe overwrites. Show a counterexample for each serious finding.” |
| Repair | “Fix the model locally, add a regression test and run the same window twice. Show the before and after.” |

The skill starts with local evidence. It proposes fixes during diagnosis and changes files when asked. It needs separate authorization for live operations. Scripts print results locally. Your agent's normal context and data settings still apply.

The Claude plugin adds `/data-engineering:incident`, `/data-engineering:review`, `/data-engineering:health-check` and `/data-engineering:learn`. The same decision guides are available in the portable core.

## Evidence and community

The [lab](lab/README.md) checks exact values, duplicate counts, replay behavior and late input. These results measure the supplied repairs. In [216 agent repair trials](docs/reports/beta-1.md), both clients passed every SQL check with v7 installed and with no skill installed. We saw no speed advantage. Independent review and the pilot remain open. Read the [comparison protocol](docs/evaluation.md) and [external fixture checks](docs/external-checks.md).

[Join the two-week pilot](docs/pilot.md) with your team. Keep a private tally of first checks, verified repairs and misleading or unsafe suggestions.

[Bring a broken pipeline](.github/ISSUE_TEMPLATE/broken_pipeline.yml), [see the roadmap](ROADMAP.md) or read [the changelog](CHANGELOG.md). Contributors are credited in release notes with their consent.

[Apache-2.0](LICENSE) · [Retained MIT terms](LICENSE-MIT) · [Attribution](NOTICE) · [Report a security issue](SECURITY.md)
