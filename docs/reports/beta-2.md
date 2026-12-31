# Does the skill load by itself?

December 31, 2026 · v7.0.0-beta.2 · [Runner](../../evals/activation.py) · [New prompts](../../evals/holdout/README.md)

We rewrote the skill description, then checked whether a fresh session opens the
skill without being told to. This report covers loading only. It does not show that
the answers are better.

## Claude Code

| Prompts | Relevant sessions that loaded it | Unrelated sessions that loaded it |
| --- | ---: | ---: |
| 46 old prompts, used for tuning, one run each | 24 of 24 | 0 of 22 |
| 40 new prompts, scored once, three runs each | 60 of 60 | 3 of 60 |

All three false loads came from one prompt, which asks whether to add a Postgres index
for a slow login endpoint. The [beta.1 wording](beta-1.md) loaded on 14 of 24 old
prompts, on an earlier Claude Code version.

## Codex

| Setting and prompts | Relevant sessions that loaded it | Unrelated sessions that loaded it |
| --- | ---: | ---: |
| Default setting, old prompts, three runs with different wordings | 45 of 67 | 4 of 55 |
| Descriptions turned on, 40 new prompts, scored once, three runs each | 58 of 60 | 7 of 60 |

By default, Codex 0.176.0 and later [show the model only a skill's name and
location](https://learn.chatgpt.com/docs/build-skills.md), so the wording has no effect there. The
[README](../../README.md#use-it-on-a-working-day) explains how to turn descriptions on. The two rows
use different prompts, so the gap between them is not an exact measure of the setting.

Both misses came from one request for a postmortem. The false loads came from three
prompts about application databases: the login index (3 of 3), a slow MongoDB comment
feed (2 of 3) and SQL injection in an Express route (2 of 3).

## How to read this

- Twenty relevant prompts is a small sample. The person who wrote the description also
  wrote the prompts, so expect lower rates on other people's wording.
- The new prompts were [committed](../../evals/holdout/README.md) before the description
  changed, and neither changed before scoring.
- Each session started in an empty project with only this skill added. Built-in client
  skills stayed available. Personal skills, plugins and hooks were off, so a setup with
  many skills may behave differently.
- Claude Code 2.1.351 used `claude-sonnet-5-5`. Its 166 sessions cost about $8.15, as
  estimated by the client. Codex 0.177.4 used `gpt-5.6-luna` at low effort, and the
  earliest of its default runs used 0.177.3. Six Codex prompts have no result because
  sessions timed out or a run stopped early, and they are left out of the counts. The
  last default run used only the 12 unrelated prompts closest to data work.
