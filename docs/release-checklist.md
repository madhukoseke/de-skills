# Release checklist

## Preview

- [ ] Run the [offline checks](../AGENTS.md) from a clean checkout using Python 3.12. Require zero failures and zero skipped tests.
- [ ] Check the portable archive and SHA-256 file, version consistency, migration notes, licensing notices and clean installation on both clients.
- [ ] Verify that only synthetic fixtures are included. Keep all model runs manually initiated.
- [ ] Tag the tested commit with v plus VERSION, publish the archive and checksum as a GitHub prerelease and label missing evidence.

## Stable

- [ ] Repeat every preview check. Resolve all critical safety findings.
- [ ] Run the [controlled comparison](evaluation.md) on the frozen candidate, including the [pilot](pilot.md).
- [ ] Require a passing report on both clients. Publish aggregate results, limitations and exclusions. Record independent comparisons separately.
- [ ] Credit contributors who opted in. Keep beta status if evidence is incomplete.
