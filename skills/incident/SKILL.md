---
name: incident
description: Respond to a production data incident — restore service, protect the data, contain the blast radius, then find the root cause.
argument-hint: "[symptom, affected system, when it started]"
disable-model-invocation: true
---

Production data is broken now. Load the data-engineering skill with the Skill tool (`data-engineering:data-engineering`); if the Skill tool can't load it, read `${CLAUDE_PLUGIN_ROOT}/skills/data-engineering/SKILL.md`. Then read `${CLAUDE_PLUGIN_ROOT}/skills/data-engineering/references/modes/incident.md` and work the incident by it, using `${CLAUDE_PLUGIN_ROOT}/skills/data-engineering/references/command-safety.md` for every command that changes anything.

The incident, as reported: $ARGUMENTS

- If the report is empty or vague, ask in one short message for the symptom consumers see, the affected system, and when it started — and in the same message give the read-only checks that apply to any data incident, so work starts now.
- Run only read-only commands yourself. For anything that writes, deletes, replays, or restarts, show the command with its recovery point and wait for the user's go-ahead.
- Keep the playbook's style: short numbered steps, one action at a time, each with its expected result. Teach after recovery, not during.
- Keep a running UTC timeline, with the evidence for each entry, for the summary and the RCA.
- When service is restored, offer an incident summary from `assets/incident-summary.md`, then a blameless RCA from `assets/postmortem-rca.md`.
