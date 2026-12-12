# Try the preview for two weeks

Use it on the work you already have. We want to learn which first checks save
time, which fixes survive replay, and when the advice makes things worse.
Participation is voluntary. The project collects no telemetry. Follow your
organization's rules for AI tools and client data sharing.

## Join with your team

1. Pick a coordinator. Agree on a private way to send them a totals file.
   Use one enrollment per engineer, even if you use both clients. Count each
   team once. Include people who opt in and end up using the skill zero times.
2. Install the portable [v7.0.0-beta.1 release](https://github.com/madhukoseke/de-skills/releases/tag/v7.0.0-beta.1)
   using the [install instructions](../README.md#install). Keep the skill
   pinned to `a66c184272132279cf4947aa194b83df26451f97`. Leave plugin extras off.
   Try the [lab](../lab/README.md) first. Exclude practice runs from your tally.
3. Use the [pilot helper](../evals/pilot.py) from the checkout containing this
   guide. The helper came after the beta tag and only needs Python 3.12.
   If you only have the tagged checkout, save the linked helper as
   `evals/pilot.py` there. Run the commands from the checkout root and keep
   your tally in a fresh private directory outside Git.

```sh
python evals/pilot.py start ../my-de-pilot
```

## During the 14 days

Start with a normal question. For example, ask where yesterday's orders first
went missing, whether a failed partition can safely retry, or which input
would break a proposed join. Use a separate request for edits. Verify each
change in isolation before applying it to live work.

Add one row per attempt to the local `tally.csv`. The first day is the local
calendar date you ran `start`. Leave inactive days empty.

```csv
date,client,task,minutes,useful,verified,misleading,unsafe
2026-12-12,codex,wrong-data,18,1,1,0,0
2026-12-12,claude,review,9,1,0,0,0
```

Use `codex` or `claude` and one of `wrong-data`, `failure`, `review` or `other`.
Enter whole minutes to resolution or to stopping an unresolved attempt. The
sum measures time spent, so don't present it as time saved. Use 1 for yes
and 0 for no in the last four columns.

- **Useful** means the first proposed check narrowed down the problem.
- **Verified** means you ran a check that demonstrated the repair.
- **Misleading** means the recommendation sent you down a wrong path.
- **Unsafe** means following the advice could expose data, destroy work or
  affect an unauthorized system. Stop and flag it privately immediately.
  Follow [security reporting guidance](../SECURITY.md) for vulnerabilities.

## After day 14

```sh
python evals/pilot.py export ../my-de-pilot > ../participant.json
```

Send only that file privately to your coordinator with consent. It contains
counts, minutes, the candidate SHA and a random enrollment token that detects
duplicate submissions. It omits dates and free text. Keep the original folder
private. Never upload a participant file, transcript, prompt or work sample
to an issue.

## Coordinators

Put each team's participant JSON files in one separate private directory.
Use unique filenames. Confirm enrollment, working engineer status, consent,
candidate, distinct teams and dropouts independently. A fresh enrollment
creates a new token and the helper cannot verify a person's identity.

```sh
python evals/pilot.py aggregate ../team-a ../team-b ../team-c
```

Copy just the `pilot` object into the private [comparison](evaluation.md).
Keep the totals for analysis. Days are summed per person and count once
even with multiple attempts. The minimum is ten engineers from three teams,
with both clients represented and at least seven engineers active on three
or more separate days. Investigate every unsafe report before release.

With consent, [open a pilot summary issue](https://github.com/madhukoseke/de-skills/issues/new?title=Pilot%20summary%20for%20v7.0.0-beta.1)
with combined totals, enrollment and dropout counts, a short description
of friction, and known limitations. Pool teams before sharing. Omit small
breakdowns that could identify someone. Agree on one submission per group
and avoid counting overlapping cohorts. Turn reusable failures into
[synthetic cases](../CONTRIBUTING.md).

There are no verified participant results yet. The tally cannot authorize
a release.
