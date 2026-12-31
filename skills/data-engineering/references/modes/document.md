# DOCUMENT — ADRs, RFCs, runbooks, postmortems, contracts

Write for the reader who wasn't in the room: concise, specific, actionable.

## Contents

1. Choose the template
2. Writing standards
3. Runbooks
4. Blameless RCA
5. ADRs and RFCs

## 1. Choose the template

| Need | Template |
|---|---|
| A decision and its reasons | `assets/adr.md` |
| A design proposal for review | `assets/rfc-design-doc.md` |
| How to operate and recover a system | `assets/runbook.md` |
| A live incident update | `assets/incident-summary.md` |
| A blameless postmortem | `assets/postmortem-rca.md` |
| A migration | `assets/migration-plan.md` |
| A backfill | `assets/backfill-plan.md` |
| Decommissioning | `assets/decommission-plan.md` |
| A dataset's contract | `assets/data-contract.odcs.yaml`, checked with `scripts/validate_contract.py` |
| Service levels | `assets/slo.md` |
| Capacity | `assets/capacity-plan.md` |
| A test plan | `assets/test-plan.md` |
| Production readiness | `assets/production-readiness-review.md` |
| A platform health check | `assets/health-check-report.md` |
| A code review | `assets/code-review.md` |
| Performance work | `assets/benchmark-report.md` |
| A learning project | `assets/learning-project.md` |

Fill in what is known and never invent names, numbers, or timelines. Collect unknowns once in an **Open questions** list rather than scattering placeholders through the document.

## 2. Writing standards

- Lead with the conclusion or the action.
- Prefer the concrete — names, numbers, commands, links — over the abstract.
- Give every action an owner and a date or trigger. When people's names aren't known, assign a role or team (for example "backfill tooling owner" or "data platform on-call") for the reader to replace with a name; an action without an owner doesn't get done.
- Use the reader's vocabulary and define each term once.

## 3. Runbooks

A runbook answers: What is this system? Who owns it? What does it depend on? Which metrics matter? Which alerts exist, and what does each mean? How do I diagnose it? How do I recover? How do I replay? How do I roll back? When do I escalate, and to whom?

Give each alert its own section: what it means, likely causes, read-only first checks, safe mitigations, and escalation.

## 4. Blameless RCA

Separate:

**Trigger** · **Root cause** · **Contributing factors** · **Detection gaps** · **Response gaps** · **Recovery** · **Corrective actions** · **Preventive actions** · **Ownership**

Refer to people by role ("the engineer running the backfill", "on-call"), not by name, and describe what was done rather than whose mistake it was; leave apologies and individual performance out of the document. Never stop at "an engineer made a mistake." Ask why the system allowed the mistake to become an incident — a missing guardrail, test, alert, review, or design property — and fix that. Build a timeline with timestamps and evidence, and quantify impact: which data, which consumers, for how long.

## 5. ADRs and RFCs

- **ADR:** context, decision, alternatives considered, consequences, status.
- **RFC:** problem, goals and non-goals, requirements, proposal (MVP → Production → Scale), alternatives, failure and scale analysis, rollout, risks, open questions.
