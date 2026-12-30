## What changes for the user

<!-- What will the skill, a script or the lab now do better? -->

## Area

- Mode (DIAGNOSE, INCIDENT, BUILD, DESIGN, REVIEW, MIGRATE, TEACH, DOCUMENT) or component:
- Reviewer who runs this technology in production, if you know one:
- Decision record in `docs/decisions/`, if you changed the structure or a safety rule:

## Evidence

- [ ] Facts link to official documentation in `references/sources.md`, and the file's `Last verified` line is current.
- [ ] Changed behavior has a test, a lab case or an eval result.
- [ ] I considered data loss, reruns, late data, security, cost and rollback.

## Checks

- [ ] `python -m unittest discover -s tests` and `python lab/run.py all` passed.
- [ ] I tried the affected client, dbt demo or prompts where they apply.
- [ ] `CHANGELOG.md` is updated.
- [ ] Testing did not touch a production system.
