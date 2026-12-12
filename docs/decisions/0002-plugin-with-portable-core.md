# ADR 0002: Ship a Claude Code plugin with a portable core skill

- Status: accepted
- Date: 2026-10-07
- Supersedes: de-skills ADR 0001 (one flagship v6 skill)

## Context

de-skills v6 shipped one vendor-neutral `data-engineering` skill: six workflows (GUIDE, DESIGN, BUILD, REVIEW, OPERATE, MODERNIZE), guardrails G001–G008, principles P001–P006, thirteen references of roughly 4–5 KB each, three utilities, an ODCS contract, and a 48-scenario benchmark. It behaves like an architect and reviewer, and it is thin exactly where daily data engineering hurts: evidence-driven debugging (Spark gets four paragraphs), incident handling, data-quality forensics, and teaching through real work.

The v7 goal is an everyday companion: investigate from evidence, ship the smallest safe fix, validate it, improve the system, and teach the principle — across debugging, incidents, building, design, review, migration, documentation, and learning.

## Decision

1. One repository that is both a Claude Code plugin and a single-plugin marketplace.
2. One model-invoked core skill, `skills/data-engineering/`, that stays portable under the Agent Skills specification, so other agents can install it with `npx skills add … --skill data-engineering`. Claude Code–specific extras are additive:
   - six specialist lens agents in `agents/`, dispatched only for high-stakes designs, readiness reviews, large diffs, and health checks;
   - four user-invoked entry points (`incident`, `review`, `health-check`, `learn`) that add no always-loaded context.
3. Eight modes replace the six workflows: DIAGNOSE, INCIDENT, BUILD, DESIGN, REVIEW, MIGRATE, TEACH, DOCUMENT.
4. References separate method from knowledge. `modes/` say how to work; `tech/` and `topics/` say what is true, using one template (mental model, evidence, diagnosis by symptom, design defaults, review checklist, anti-patterns, version-sensitive facts).
5. Facts are verified against official documentation and stamped with a `Last verified` date. Prices are never hard-coded.
6. Quality is measured with the native `claude plugin eval` (with-plugin and no-plugin arms) instead of a custom harness.

## v6 port disposition

| v6 asset | v7 disposition |
| --- | --- |
| Guardrails G001–G008 | Kept with IDs in the SKILL.md safety rails and `principles.md` |
| Principles P001–P006 | Kept with IDs in `principles.md` |
| Trust boundary | Kept in SKILL.md |
| Workflows `GUIDE`, `OPERATE`, `MODERNIZE` | Became TEACH or DESIGN; DIAGNOSE and INCIDENT; MIGRATE |
| Thirteen references | Rewritten deeper into `tech/` and `topics/`; sound content reused |
| `inspect_project.py`, `estimate_capacity.py`, `validate_contract.py` | Ported; the capacity estimator gains scale-factor tables |
| ODCS contract, profile schema, notice | Ported; the ODCS version is re-verified at port time |
| Ten Markdown templates | Eight ported and upgraded; `pipeline-design` and `implementation-plan` fold into `rfc-design-doc`; eight new templates |
| 48 benchmark scenarios, 80 trigger cases | Seed the realistic eval suite and trigger set |
| Provider adapters, dist bundles, JSON result schema, custom benchmark harness | Dropped: portability comes from the Agent Skills spec, and native evals replace the harness |

## Consequences

- The workflow vocabulary changes. Requests still route by intent, so prompts written for v6 keep working.
- Installing the old v4 `data-engineering-best-practices` skill alongside this plugin splits triggering; remove it when installing v7.
- Multi-agent review belongs to the plugin. Other agents get the same lenses applied inline from the core skill.
- License and attribution follow [NOTICE](../../NOTICE).
