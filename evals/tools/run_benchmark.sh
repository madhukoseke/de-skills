#!/usr/bin/env bash
# Resumable benchmark for plan-limited accounts: each case runs as its own `claude plugin eval` invocation,
# cases with a complete result are skipped, and the script stops at the first usage-limit failure, so
# running it again after the limit resets continues where it stopped.
#
# Usage: evals/tools/run_benchmark.sh [results-dir] [runs]
#   results-dir defaults to evals/results/benchmark (gitignored); runs defaults to 3.
#   MODEL and JUDGE override the pinned models (default claude-sonnet-5-5). JOBS sets concurrency
#   (default 2): more parallel runs share one rate limit, and throttled runs time out.
set -u
REPO=$(cd "$(dirname "$0")/../.." && pwd)
OUT=${1:-$REPO/evals/results/benchmark}
RUNS=${2:-3}
MODEL=${MODEL:-claude-sonnet-5-5}
JUDGE=${JUDGE:-claude-sonnet-5-5}
JOBS=${JOBS:-2}
REPORT=$REPO/evals/tools/benchmark_report.py
mkdir -p "$OUT"
cd "$REPO" || exit 1

for dir in $(find evals -name prompt.md -not -path "*/trigger/*" -not -path "*/results/*" | sed 's|/prompt.md||' | sort); do
  name=$(basename "$dir")
  mode=$(basename "$(dirname "$dir")")
  result="$OUT/$name/aggregate-result.json"
  python3 "$REPORT" --check "$result" && continue
  extra=()
  # Only BUILD cases get write access, so other answers stay in the final message their graders read.
  [ "$mode" = build ] && extra+=(--allow-tools Write Edit)
  [ -f "$dir/case.yaml" ] && extra+=(--scaffold)
  claude plugin eval . --case "$name" --runs "$RUNS" -j "$JOBS" --model "$MODEL" --judge-model "$JUDGE" \
    --trust-plugin --no-publish --threshold 0 --max-cost-usd 3 ${extra[@]+"${extra[@]}"} \
    --output-dir "$OUT/$name" > "$OUT/$name.log" 2>&1
  if ! python3 "$REPORT" --check "$result"; then
    echo "$(date +%T) $name incomplete (usage limit or failed run); run this script again to resume" >&2
    exit 3
  fi
  echo "$(date +%T) $name done"
done
python3 "$REPORT" "$OUT"
