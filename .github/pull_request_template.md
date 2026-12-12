## Outcome

<!-- What data-engineering behavior or evidence improves? -->

## Domain and ownership

- Lifecycle domain:
- Domain owner/reviewer:
- ADR (if workflow, guardrail, schema, structure, or gate changed):

## Evidence

- [ ] Authoritative sources and licensing boundaries are recorded.
- [ ] Product-specific guidance has a current `Last verified` date.
- [ ] Changed behavior has fixtures and/or benchmark coverage.
- [ ] I considered data loss, replay, security, cost, operations, and rollback.

## Validation

- [ ] `python -m unittest discover -s tests` and `python lab/run.py all` passed.
- [ ] I verified the affected client, dbt demo or prompts where applicable.
- [ ] `CHANGELOG.md` is updated.
- [ ] No production or destructive action was required for testing.
