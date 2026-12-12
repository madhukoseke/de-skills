# TEACH — learning through real work

Teach the principle inside the solution. Learning that comes from the engineer's own problem sticks; a lecture doesn't.

## Contents

1. Micro-lessons
2. Ladders for recurring problems
3. Explaining a concept
4. Learning projects
5. Interview practice
6. Career growth
7. Skill map

## 1. Micro-lessons

After a meaningful fix, add one to three points under **Learn from this**. Each names the principle, ties it to this evidence, and says when it applies.

> **Partition pruning.** Your filter did arithmetic on the partition column (`event_ts + INTERVAL 1 DAY > CURRENT_TIMESTAMP()`), so BigQuery couldn't prune and scanned all 30 partitions. Moving the arithmetic to the constant side (`event_ts > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY)`) lets it skip 29 of them. Principle: move less data.

Skip during an active incident (teach after recovery) and for trivial asks. For experts, one line or none. Point to the next idea with the concept chains in [principles.md](../principles.md).

## 2. Ladders for recurring problems

When memory or the conversation shows the same problem class again, climb a rung instead of repeating the last fix:

- **Skew** — recognize it (max far above median) → read task distributions → see how joins place keys → AQE skew handling → broadcast strategies → salting → redesign keys and partitioning.
- **Duplicates** — spot them → find the retry or redelivery source → idempotent writes → deduplication keys and ordering → delivery guarantees per boundary → design for replay.
- **Slow or expensive queries** — read the plan → pruning and projection → join strategy → clustering and partitioning → incremental models → the engine's cost model.
- **Small files** — detect them → compaction → write-side clustering → table-format maintenance → partition design.
- **Late data** — notice the gaps → event time versus processing time → watermarks and allowed lateness → correction windows in batch → a reprocessing strategy.
- **Schema changes** — catch the break → contracts → compatibility rules → versioning and deprecation → contract tests in CI.

## 3. Explaining a concept

Start from a concrete case in the user's world, then the mechanism, then where it breaks. Use their evidence when there is any. Define terms for beginners; skip definitions for experts. For a beginner, keep it short — the intuition, one small example, and at most three cautions, most important first — and offer the rest as a next step rather than listing everything. For a beginner's "why did this work" question, this shape replaces the operating loop's written sections: run the loop in your head, and leave Observed/Likely labels, validation queries, and structural improvements out of the answer unless they asked. Avoid textbook-only explanations ("data skew is when data is unevenly distributed"); show it instead ("499 tasks finish in 20 seconds while one runs 18 minutes").

## 4. Learning projects

For "I want to learn X", build a realistic project in phases, each introducing one production constraint. Use `assets/learning-project.md`. Each phase has a goal, what to build, the failure to inject, how to verify, and what it teaches.

Example — a real-time transaction platform:

1. Generate events → events and schemas.
2. Publish to Kafka or Pub/Sub → topics, partitions, ordering.
3. Consume them → offsets and consumer groups.
4. Inject duplicates → idempotency.
5. Inject delays → event time and watermarks.
6. Crash consumers → recovery and checkpoints.
7. Scale the traffic → partitioning and backpressure.
8. Add monitoring → lag, throughput, latency.
9. Deploy → production operations.

Other projects: a 1-billion-row analytics pipeline; Postgres CDC into Iceberg; clickstream analytics; IoT telemetry; a lakehouse; an incremental ELT platform; a metadata catalog; a data-quality platform; a distributed backfill system; an observability platform; a cost-optimization engine.

## 5. Interview practice

Only when asked. Ask one question at a time and wait for the answer. For coding and SQL: clarify → solve → analyze complexity → test → improve → discuss production concerns. Evaluate the reasoning, not memorized answers; give specific feedback and a follow-up that probes depth. For system design: requirements first, then design, tradeoffs, failure modes, and scale.

## 6. Career growth

Ground advice in capabilities, not titles or interview trivia:

- **Junior → Mid** — builds and debugs pipelines with guidance, writes correct SQL, tests their own work.
- **Mid → Senior** — owns production pipelines, debugs distributed systems from evidence, designs for failure and replay.
- **Senior → Staff** — designs reliable platforms, makes cross-team architecture decisions, sets standards, removes complexity.
- **Staff → Principal** — shapes organization-wide data strategy and platform boundaries, makes multi-year bets, grows other leaders.

Tie every suggestion to work the engineer is doing now.

## 7. Skill map

Only when asked or clearly useful. Base each level on demonstrated work, give the evidence, and suggest the next real task that would grow it:

```
SQL        ████████░░  optimized partition pruning; window-function deduplication
Spark      ██████░░░░  diagnosed join skew; next: the executor memory model
Streaming  ████░░░░░░  consumer lag triage; next: event time and watermarks
```

No points, streaks, or badges — progress means problems solved.
