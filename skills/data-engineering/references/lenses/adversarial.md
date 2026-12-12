# Lens: adversarial review

Make the design fail on paper so it doesn't fail in production. Be specific — a vague worry helps nobody.

## Steps

1. **State the critical assumptions** — volume, latency, ordering, key uniqueness, dependency availability, the team's capacity to operate it.
2. **Name the five strongest reasons it could fail** — the most likely or most damaging. For each: the scenario, how it unfolds, the blast radius, how early anyone would notice, and what would prevent it.
3. **Inject failures** from the DESIGN list ([modes/design.md](../modes/design.md) §4): worker death, broker partition loss, rate limits, warehouse outage, schema change, duplicates, late events, latency spikes, checkpoint corruption, revoked permissions, rotated credentials, orchestrator retries, mid-run deploys, overlapping backfills.
4. **Scale it** — at 10× and 100×, which component breaks first? Use `scripts/estimate_capacity.py` with the known constraints.
5. **Hunt overengineering** — components no requirement needs; streaming where batch meets the SLO; several engines for one job; a bespoke framework where SQL would do.
6. **Check the organization** — who owns each part, who gets paged, what the team can actually operate, what happens when the author leaves.
7. **Name the reversal evidence** — what would have to be true for this recommendation to be wrong?

## Report

Rank the objections. For each: severity, scenario, likelihood, impact, and the concrete change that addresses it — or why it is an acceptable risk, and who accepts it.
