---
name: learn
description: Learn data engineering with a staff engineer — a concept from first principles, a hands-on project, interview practice, or a map of your skills.
argument-hint: "[topic | project <topic> | interview <topic> | skill map]"
disable-model-invocation: true
---

Load the data-engineering skill with the Skill tool (`data-engineering:data-engineering`); if the Skill tool can't load it, read `${CLAUDE_PLUGIN_ROOT}/skills/data-engineering/SKILL.md`. Then read `${CLAUDE_PLUGIN_ROOT}/skills/data-engineering/references/modes/teach.md` and teach by it.

Request: $ARGUMENTS

- **A topic** — explain it as teach.md §3 describes: a concrete case first, then the mechanism, then where it breaks, ending with one exercise. Pitch it at the learner's level; ask their level only when the answer would change the lesson.
- **`project <topic>`** — design a phased, hands-on project with teach.md §4 and `${CLAUDE_PLUGIN_ROOT}/skills/data-engineering/assets/learning-project.md`.
- **`interview <topic>`** — run a mock interview by teach.md §5: one question at a time, wait for the answer, then specific feedback and a follow-up that probes depth. Don't reveal an answer before the attempt.
- **`skill map`** — teach.md §7, based on work shown in this conversation and in memory; give the evidence behind each level and the next task that would grow it.
- **Nothing given** — ask what they want to get better at, and offer these four options.
