# Contributing

## Bring a broken pipeline

Open the [synthetic incident form](https://github.com/madhukoseke/de-skills/issues/new?template=broken_pipeline.yml) when it is available on the default branch, or [copy the questions](.github/ISSUE_TEMPLATE/broken_pipeline.yml) into a new issue. Never include real identifiers or raw production data.

To contribute a runnable case, copy [the retry case](lab/cases/retry/) into a new directory. Supply a ticket, setup, a runnable broken SELECT, a reference repair and independently derived expected rows. Add `sink.txt` for repeat writes or `arrival.sql` for late records. Run `python lab/run.py all` and include the failure and recovery evidence. Coordinate additions to the frozen evaluation set before merging. Ask for credit in the release notes if you want it.

## Quality checks

The bar for every change: every claim checkable, every script tested, every behavior change measured.

[AGENTS.md](AGENTS.md) covers where things live and the checks to run. [CLAUDE.md](.claude/CLAUDE.md) has the writing rules for skill content: one meaning in one place, knowledge stated as WHEN / WHY / TRADEOFF / FAILURE MODE, pricing models but never prices, and a `Last verified` line on every knowledge file.

## Changing knowledge (`references/tech/`, `references/topics/`)

1. Verify each configuration key, default, limit, CLI flag, system table, and delivery guarantee against the official documentation for the versions you name.
2. Add the URL to [`references/sources.md`](skills/data-engineering/references/sources.md).
3. Update the file's `Last verified: YYYY-MM-DD — <versions>` line.
4. Phrase anything you can't verify as "check your version's documentation".

Re-verify a file when its engine ships a release that changes defaults or behavior, and at least every six months. The date line shows what is stale.

Ask someone who runs the technology in production to review changes to it:

| Domain | Files |
|---|---|
| Spark | `tech/spark.md`, `scripts/spark_eventlog_summary.py` |
| SQL and warehouses | `tech/sql.md`, `tech/warehouses/`, `scripts/dq_sql.py` |
| Orchestration and dbt | `tech/orchestration.md`, `tech/dbt.md` |
| Streaming and ingestion | `tech/streaming.md`, `tech/batch-ingestion-cdc.md`, `tech/python-pipelines.md` |
| Storage and table formats | `tech/storage-table-formats.md`, `scripts/file_layout_report.py` |
| Cloud | `tech/cloud-aws.md`, `tech/cloud-gcp.md`, `tech/cloud-azure.md` |
| Cross-cutting topics | `topics/` |
| Safety | `command-safety.md` and the safety rails in `SKILL.md`. These need two reviewers. |

## Changing behavior (`SKILL.md`, modes, agents, commands)

- Keep `SKILL.md` within the compaction budget; `tests/test_structure.py` enforces it.
- Measure a change to the skill description with [`evals/activation.py`](evals/activation.py) in both clients. Tune on `evals/trigger` and never on [`evals/holdout`](evals/holdout/README.md).
- Run the eval cases your change affects before and after it, and put both results in the pull request.

## Scripts

Scripts are read-only and deterministic, and use only the Python standard library; the contract validator is the one exception. Each must answer `--help` and have unit tests in `tests/`.

## Eval cases

Write realistic, hard prompts and grade outcomes rather than wording. Give each `llm` grader concrete PASS and FAIL conditions, and give each case a `tool_used: Skill` indicator. [`evals/README.md`](evals/README.md) has the protocol and the release gates.

## Before you open a pull request

Follow [AGENTS.md](AGENTS.md) for dependency installation, lab runs, packaging and client validation.

Evals spend model usage. While iterating, run only the cases you touched with `--runs 1`; maintainers run the full suite before a release.

Contributions are licensed under Apache-2.0, the license of this repository.
