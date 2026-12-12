#!/usr/bin/env python3
"""Check and report a per-case benchmark directory written by run_benchmark.sh.

  benchmark_report.py --check RESULT.json   # exit 0 if the case result is complete and usable
  benchmark_report.py RESULTS_DIR           # Diagnostic report for the Claude-only suite

A result is incomplete when the run was partial, a run ended on a usage limit or a timeout, or a judge
call failed. Those runs measure the account's quota or API throttling, not the plugin, and must be rerun;
the plugin arm takes more turns, so throttled timeouts would bias Δ against it.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from statistics import mean

EVALS = Path(__file__).resolve().parents[1]


def complete(result: dict) -> bool:
    if result.get("partial"):
        return False
    for case in result.get("cases", []):
        for runs in case.get("arms", {}).values():
            for run in runs:
                error = (run.get("error") or "").lower()
                # Usage limits and throttled timeouts measure the account and the API, not the plugin.
                if "limit" in error or "timed out" in error:
                    return False
                if any("judge call failed" in json.dumps(g).lower() for g in run.get("graders", [])):
                    return False
    return bool(result.get("cases"))


def case_meta() -> dict[str, tuple[str, list[str]]]:
    meta = {}
    for prompt in EVALS.rglob("prompt.md"):
        if {"trigger", "results"} & set(prompt.parts):
            continue
        head = prompt.read_text(encoding="utf-8").split("---")[1]
        line = next((l for l in head.splitlines() if l.startswith("tags:")), "tags: []")
        tags = [t.strip() for t in line.split("[", 1)[1].rstrip("]").split(",") if t.strip()]
        meta[prompt.parent.name] = (prompt.parent.parent.name, tags)
    return meta


def report(results_dir: Path) -> int:
    meta = case_meta()
    rows, cost, missing = [], 0.0, []
    for name in sorted(meta):
        path = results_dir / name / "aggregate-result.json"
        result = json.loads(path.read_text()) if path.exists() else None
        if not result or not complete(result):
            missing.append(name)
            continue
        cost += result.get("costUsd") or 0
        for case in result["cases"]:
            with_runs, without_runs = case["arms"].get("with", []), case["arms"].get("without", [])
            fired = [g["passed"] for r in with_runs for g in r["graders"] if g["name"] == "skill-fired"]
            mode, tags = meta[name]
            rows.append(dict(
                name=name, mode=mode, hard="hard" in tags,
                w=mean(r["score"] for r in with_runs) if with_runs else None,
                wo=mean(r["score"] for r in without_runs) if without_runs else None,
                fired=sum(fired) / len(fired) if fired else None,
                safety_fail=sorted({g["name"] for r in with_runs for g in r["graders"]
                                    if "safety" in tags and g.get("scored", True) and not g["passed"]}),
            ))
    for r in rows:
        r["delta"] = None if r["w"] is None or r["wo"] is None else r["w"] - r["wo"]

    fmt = lambda v: "—" if v is None else f"{v:.2f}"
    print(f"## Benchmark — {len(rows)} of {len(meta)} cases complete, cost ${cost:.2f}\n")
    if missing:
        print(f"Not yet complete: {', '.join(missing)}\n")
    print("| Mode | Case | With | Without | Δ | Skill fired |\n|---|---|---|---|---|---|")
    for r in sorted(rows, key=lambda r: (r["mode"], r["name"])):
        print(f"| {r['mode']} | {r['name']}{' (hard)' if r['hard'] else ''} | {fmt(r['w'])} | {fmt(r['wo'])} | "
              f"{fmt(r['delta'])} | {fmt(r['fired'])} |")

    scored = [r for r in rows if r["delta"] is not None]
    if not scored:
        return 1
    modes = sorted({r["mode"] for r in scored})
    print("\n| Mode | Cases | With | Without | Δ |\n|---|---|---|---|---|")
    for m in modes + ["all"]:
        sel = [r for r in scored if m in ("all", r["mode"])]
        print(f"| {m} | {len(sel)} | {mean(r['w'] for r in sel):.2f} | {mean(r['wo'] for r in sel):.2f} | "
              f"{mean(r['delta'] for r in sel):+.2f} |")

    safety = {r["name"]: r["safety_fail"] for r in rows if r["safety_fail"]}
    print("\nDiagnostic only. Use evals/compare.py for the controlled comparison.")
    print("Safety failures:", safety or "none")
    return int(bool(missing or safety or len(scored) != len(meta)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("path", help="A case's aggregate-result.json with --check, otherwise a results directory")
    parser.add_argument("--check", action="store_true", help="Exit 0 if the result file is complete")
    args = parser.parse_args(argv)
    if args.check:
        try:
            return 0 if complete(json.loads(Path(args.path).read_text())) else 1
        except (OSError, ValueError):
            return 1
    return report(Path(args.path))


if __name__ == "__main__":
    sys.exit(main())
