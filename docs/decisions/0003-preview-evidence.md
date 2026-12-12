# ADR 0003. Separate preview checks from stable evidence

Accepted 2026-12-12. The earlier Claude-only suite measured an average baseline
of approximately 0.89 across 37 usable local cases. A 0.15 improvement cannot
fit inside the remaining 0.11 on those cases. The previous 34-case report
remains in the [evaluation history](../../evals/README.md).

Preserve that suite as a diagnostic. Use repeatable local repairs, artifact
checks and client discovery for the preview. Use [paired trials](../evaluation.md)
and voluntary repeat usage to decide whether the stable release adds value.
Report negative findings. Do not pool results across models or rewrite old scores.
