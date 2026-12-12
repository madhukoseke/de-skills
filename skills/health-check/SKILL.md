---
name: health-check
description: Health check of a data repository or platform — inventory, anti-pattern scan, and specialist lenses, reported as the top risks, quick wins, and long-term improvements, each with evidence.
argument-hint: "[repository path, default: current directory]"
disable-model-invocation: true
allowed-tools:
  - Bash(python3 ${CLAUDE_PLUGIN_ROOT}/skills/data-engineering/scripts/inspect_project.py *)
  - Bash(python3 ${CLAUDE_PLUGIN_ROOT}/skills/data-engineering/scripts/scan_antipatterns.py *)
---

Load the data-engineering skill with the Skill tool (`data-engineering:data-engineering`); if the Skill tool can't load it, read `${CLAUDE_PLUGIN_ROOT}/skills/data-engineering/SKILL.md`. Then read §6 of `${CLAUDE_PLUGIN_ROOT}/skills/data-engineering/references/modes/review.md` and follow it.

Repository: $ARGUMENTS — the current working directory when empty.

1. **Inventory.** Run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/data-engineering/scripts/inspect_project.py <path> --format markdown`, then read what it points to: READMEs, DAGs and schedules, models and their tests, jobs, CI, infrastructure code, contracts, and runbooks.
2. **Candidates.** Run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/data-engineering/scripts/scan_antipatterns.py <path>`. Confirm each candidate in the code before you report it, and drop the ones that don't hold. Treat the counts as a pointer to where to look, not as a score.
3. **Lenses.** For anything beyond a small repository, and when the plugin's agents are available, dispatch `de-reliability-reviewer`, `de-correctness-reviewer`, `de-performance-cost-reviewer`, and `de-security-reviewer` in parallel, each pointed at the parts of the repository its lens covers, along with the inventory. Otherwise apply the lens checklists yourself.
4. **Report** with `${CLAUDE_PLUGIN_ROOT}/skills/data-engineering/assets/health-check-report.md`: the top three risks, top three quick wins, and top three long-term improvements, each with evidence and rough effort, plus what you couldn't check. No numeric scores.

This is a read-only review: don't change files or run anything against live systems.
