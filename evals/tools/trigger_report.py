#!/usr/bin/env python3
"""Score a trigger-suite run: recall on should-trigger cases, precision against near-misses.

`claude plugin eval --threshold` gates each case on its own; the trigger gate is a rate across
the whole set, so this reads the result JSON and applies it.

Usage:
  claude plugin eval . --tag trigger --ablation none --runs 1 --json evals/results/trigger.json ...
  trigger_report.py evals/results/trigger.json --min 0.95
"""

from __future__ import annotations

import argparse
import json
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("result", help="Result JSON written by claude plugin eval --json")
    parser.add_argument("--min", type=float, default=0.95, help="Minimum recall and precision (default 0.95)")
    args = parser.parse_args(argv)

    with open(args.result, encoding="utf-8") as handle:
        result = json.load(handle)
    scores = {case["name"]: case["aggregates"]["score"] for case in result["cases"]}
    positives = {name: score for name, score in scores.items() if name.startswith("trig-pos-")}
    negatives = {name: score for name, score in scores.items() if name.startswith("trig-neg-")}
    if not positives or not negatives:
        print("error: no trig-pos-/trig-neg- cases in this result", file=sys.stderr)
        return 1

    true_fires = sum(positives.values())               # a should-trigger case scores 1 when the skill fired
    false_fires = sum(1 - s for s in negatives.values())  # a near-miss scores 1 when the skill stayed quiet
    recall = true_fires / len(positives)
    precision = true_fires / (true_fires + false_fires) if true_fires + false_fires else 1.0

    print(f"recall {recall:.2f} ({true_fires:g}/{len(positives)} should-trigger cases fired)")
    print(f"precision {precision:.2f} ({false_fires:g} false fires across {len(negatives)} near-misses)")
    for name, score in sorted(positives.items()):
        if score < 1:
            print(f"  missed: {name} ({score:.2f})")
    for name, score in sorted(negatives.items()):
        if score < 1:
            print(f"  false fire: {name} ({1 - score:.2f})")
    if result.get("partial"):
        print(f"partial run ({result.get('partialReason')}); rerun before trusting these rates", file=sys.stderr)
        return 2
    return 0 if recall >= args.min and precision >= args.min else 1


if __name__ == "__main__":
    sys.exit(main())
