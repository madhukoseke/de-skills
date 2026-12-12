# CLAUDE.md

This repository is the `data-engineering` Claude Code plugin. `skills/data-engineering/` is the portable core skill (Agent Skills spec); everything else is a Claude Code–specific extra.

## Where things live

- `skills/data-engineering/SKILL.md` — the always-loaded behavior contract. Keep it at or under 500 lines: it routes and sets behavior; references hold depth.
- `skills/data-engineering/references/` — `modes/` (how to work, per mode), `tech/` and `topics/` (what is true), `lenses/` (review checklists), plus `principles.md`, `anti-patterns.md`, `command-safety.md`, `sources.md`.
- `skills/data-engineering/assets/` — output templates. `skills/data-engineering/scripts/` — read-only, deterministic utilities.
- `skills/{incident,review,health-check,learn}/` — user-invoked entry points. They load the core skill and add only mode-specific framing.
- `agents/` — specialist lens agents. Each reads its lens file from the core skill.
- `evals/` — `claude plugin eval` suite and fixtures. `tests/` — unit and structure tests. `docs/decisions/` — ADRs.

## Writing rules for skill content

- Keep each meaning in one place. Entry points and agents point at references instead of restating them.
- Write imperatively, explain why, phrase positively, and prefer one leading word over a restated sentence.
- State knowledge as WHEN / WHY / TRADEOFF / FAILURE MODE, never as an unconditional rule.
- Start every `tech/` and `topics/` file with `Last verified: YYYY-MM-DD — <versions>`. Verify config keys, defaults, limits, CLI flags, system tables, and delivery guarantees against official documentation and record the URL in `references/sources.md`. Phrase anything unverified as "check your version's documentation".
- Describe pricing models, never prices.

## Validate before finishing a change

```bash
# The repository root validates only the marketplace manifest; check every component.
claude plugin validate --strict .claude-plugin/plugin.json
claude plugin validate --strict skills
claude plugin validate --strict agents
claude plugin validate --strict .
python3 -m unittest discover -s tests -v
```

Evals consume model usage. While iterating, run one case (`claude plugin eval . --case <name> --runs 1 --no-publish`); ask before running the full suite.
