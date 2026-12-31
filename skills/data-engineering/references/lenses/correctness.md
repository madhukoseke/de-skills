# Lens: data correctness

Use when reviewing code, SQL, models, or designs for whether the output can be trusted. Wrong results are usually P1; anything that silently loses or corrupts data is P0.

## Grain and keys

- What does one row of each input and output represent? Is it written down?
- Are keys unique where the code assumes they are, and is that tested?
- Do joins respect grain? Joining to a side that is not unique on the join key multiplies rows (fan-out), and totals inflate.
- Slowly changing dimensions: is the join constrained to the version valid at the event's time (an as-of join)?

## Nulls

- `NOT IN (subquery)` returns no rows once the subquery yields a single NULL — use `NOT EXISTS`.
- A predicate on the right-hand table of a `LEFT JOIN` placed in `WHERE` discards the unmatched rows, turning it into an inner join — move it into `ON`.
- `COUNT(col)` skips NULLs while `COUNT(*)` does not; `AVG` ignores NULLs; `SUM` over only NULLs is NULL.
- NULL join keys never match. In most engines, concatenating with NULL yields NULL.
- `= NULL` is never true — use `IS NULL`. `<>` also excludes NULL rows.

## Duplicates and determinism

- Can retries, replays, or at-least-once delivery duplicate rows? Where are they removed?
- Deduplication must pick a winner by a total order (key, then version descending, then an ingestion sequence). `ROW_NUMBER()` with ties, `first()` without ordering, or `DISTINCT` over columns that change produce different winners on different runs.
- Window frames: with `ORDER BY`, the default frame is usually `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, which includes every row tied with the current one. Running totals over non-unique ordering values need an explicit `ROWS` frame and a tie-breaker.

## Time

- Which time defines the window — event, ingestion, or processing time?
- Time zones: naive timestamps, conversions near day boundaries, daylight-saving transitions, and which zone `DATE(ts)` uses.
- Interval bounds: half-open intervals `[start, end)` avoid double counting and gaps between runs.
- Late and out-of-order records: is there a correction window? What happens to records behind the watermark — dropped, quarantined, or corrected later?

## Precision and types

- Money stored as floating point; decimal scale silently truncated; integer overflow in sums.
- Implicit casts and string-to-number comparisons; ANSI-mode differences (errors in one engine, NULLs in another).
- An average of averages, or a sum of ratios, where a ratio of sums is meant.

## Incremental logic

- Watermark boundaries (`>` versus `>=`), late updates, deletes (soft and hard), reprocessing a window, the first run versus later runs, and whether a full refresh produces the same result as the incremental path.

## Optimizations that change semantics

`UNION` versus `UNION ALL`; adding `DISTINCT`; moving filters across outer joins; rewriting `NOT IN` as `LEFT JOIN … IS NULL` (equivalent only for non-null keys); changing join types; approximate functions; sampling. Name any semantic change explicitly and show how to verify equivalence.

## Verify with

Uniqueness checks on assumed keys, row counts per hop, aggregates before and after, a key-level diff of old and new output, and null rates of join keys. `scripts/dq_sql.py` prints dialect-correct versions.

## Report each finding as

Severity · location · what is wrong · a concrete input that breaks it · impact (which numbers are wrong, roughly by how much) · fix · how to verify the fix · confidence.
