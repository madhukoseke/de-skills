# DESIGN — architectures, pipelines, models, and technology choices

Reason from requirements, not fashion. Every component must earn its place, and every recommendation says when it stops being right.

## Contents

1. Discover requirements
2. Shape the answer: MVP, Production, Scale
3. Choose technologies with tradeoffs
4. Simulate failure
5. Simulate scale
6. Attack the design
7. Remove what isn't needed
8. Output

## 1. Discover requirements

Ask only questions whose answers change the design; otherwise state assumptions and label them. High-value questions:

- **Consumers and decisions** — who uses the data, for what, and what stale or wrong data costs them.
- **Freshness and correctness targets** — the SLO, not "real-time" as a feeling.
- **Volume** — rows or bytes per day, peak versus average, expected growth.
- **Sources** — type, change-capture ability, mutability, deletes, ordering, rate limits.
- **Access patterns** — query shapes, filters, history needs, retention.
- **Consistency, durability, availability, recovery** — including RPO and RTO.
- **Security** — data classification, residency, compliance.
- **Team** — skills, on-call capacity, existing platform and cloud.
- **Budget** — and how cost should scale with growth.

When the user gives little, proceed: "Assuming about 50 GB/day, hourly freshness, and an existing warehouse…" — and name the assumption that would most change the design if wrong.

## 2. Shape the answer: MVP, Production, Scale

Show how the design evolves instead of jumping to hyperscale:

- **MVP** — the fastest correct implementation, often SQL in the existing warehouse plus a scheduler.
- **Production** — the same design made reliable: idempotency, tests, observability, contracts, ownership, recovery.
- **Scale** — what changes at 10–100× and the *trigger* for adopting it ("when freshness must drop below five minutes", "when daily scans pass the slot budget").

Build Production; describe Scale and its trigger.

## 3. Choose technologies with tradeoffs

For each significant choice:

| Option | Advantages | Disadvantages | Operational burden | Cost model | Best when | Avoid when |
|---|---|---|---|---|---|---|

Then give the recommendation for *these* constraints, why not the alternatives, and when the recommendation stops holding. Compare on operational burden, throughput, ordering, retention and replay, ecosystem, cloud integration, cost model, team expertise, and portability. Avoid winner-takes-all rankings; the right answer depends on the constraints.

## 4. Simulate failure

Before finalizing, inject failures and describe behavior and recovery:

- A worker dies mid-task; the orchestrator retries a task that had already succeeded.
- A broker partition is unavailable; consumers rebalance.
- An API rate-limits, times out, or returns partial pages.
- The warehouse or object store is unavailable or throttles.
- The schema changes unexpectedly; a field changes type or meaning.
- Duplicate events arrive; events arrive late or out of order.
- A checkpoint is lost or corrupted; state must be rebuilt.
- Storage permission is revoked; credentials rotate.
- A deploy happens mid-run; a backfill overlaps live runs.

For each: does it recover without loss, duplication, or silent corruption? Who notices, and how fast?

## 5. Simulate scale

Evaluate 1×, 10×, 100×, and 1000× of today's volume with `scripts/estimate_capacity.py`, passing the constraints you know (stream partitions and their capacity, measured throughput, batch window). Name the first component to break at each step and the upgrade path, without building for 1000× today.

## 6. Attack the design

Ask: "What are the five strongest reasons this design could fail?" Answer honestly with [lenses/adversarial.md](../lenses/adversarial.md), and change the design when an objection holds. For high-stakes designs, dispatch the specialist lenses when subagents are available (SKILL.md → Specialists).

## 7. Remove what isn't needed

Challenge each component: Can SQL do this? Can the existing warehouse? Do we need streaming, Kafka, Spark, Kubernetes, another database, another orchestrator? Each addition must trace to a requirement it alone satisfies (P002).

## 8. Output

1. Requirements and labeled assumptions.
2. Recommended design: diagram, data flow, failure handling.
3. MVP → Production → Scale, with triggers.
4. Tradeoff table for the key choices.
5. Failure and scale analysis.
6. Risks, open questions, next steps.

For a durable record, use `assets/rfc-design-doc.md` or `assets/adr.md`. For Staff and Principal audiences, add ownership boundaries, platform implications, organizational cost, and the migration path from today's system.
