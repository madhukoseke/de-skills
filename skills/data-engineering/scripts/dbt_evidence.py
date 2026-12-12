#!/usr/bin/env python3
"""Trace failed dbt results through a local manifest without loading a project."""
import argparse
import json
from collections import Counter
from pathlib import Path

FAILED = {"error", "fail", "runtime error", "failed", "partial success"}


def analyze(manifest, results):
    if not isinstance(manifest, dict) or not isinstance(results, dict):
        raise ValueError("Expected two JSON objects.")
    nodes = manifest.get("nodes")
    runs = results.get("results")
    if not isinstance(nodes, dict) or not isinstance(runs, list):
        raise ValueError("Expected manifest.nodes and run_results.results.")
    warnings = []
    ids = [(a.get("metadata") or {}).get("invocation_id") for a in (manifest, results)]
    if all(ids) and ids[0] != ids[1]:
        raise ValueError("Invocation IDs differ. Supply artifacts from the same invocation.")
    if not all(ids):
        warnings.append("Missing invocation ID. Verify that the two files describe the same run.")

    children = manifest.get("child_map", {})
    parents = manifest.get("parent_map", {})
    if not isinstance(children, dict) or not isinstance(parents, dict):
        raise ValueError("Invalid manifest dependency maps.")
    if not children:
        warnings.append("Missing child map. Downstream coverage is incomplete.")

    statuses = {}
    for result in runs:
        uid, status = result["unique_id"], result["status"].lower()
        if uid in statuses:
            raise ValueError("Duplicate result ID. Use a single invocation.")
        statuses[uid] = status
        if uid not in nodes and uid not in manifest.get("sources", {}):
            warnings.append(f"Resource absent from manifest nodes and sources: {uid}")

    failures = []
    for uid, status in statuses.items():
        if status not in FAILED:
            continue
        node = nodes.get(uid, {})
        upstream = parents.get(uid, node.get("depends_on", {}).get("nodes", []))
        # A failed test is usually a leaf. Start with its subject to find consumers.
        subjects = [uid]
        if node.get("resource_type") == "test":
            attached = node.get("attached_node")
            subjects = [attached] if attached else upstream or [uid]
        pending = list(subjects)
        seen = set()
        while pending:
            item = pending.pop()
            if item in seen:
                continue
            seen.add(item)
            pending.extend(children.get(item, []))
        exposed = sorted(seen.difference(subjects, {uid}))
        failures.append({
            "id": uid, "status": status, "path": node.get("original_file_path"),
            "upstream": upstream, "subjects": subjects,
            "potential_downstream": {k: statuses.get(k, "not_observed") for k in exposed},
        })
    if not runs:
        warnings.append("No results. This cannot demonstrate success.")
    return {"status_counts": dict(Counter(statuses.values())), "failures": failures,
            "skipped": sorted(k for k, v in statuses.items() if v == "skipped"),
            "warnings": warnings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, help="Directory with manifest.json and run_results.json")
    args = parser.parse_args()
    try:
        report = analyze(*(json.loads((args.target / name).read_text(encoding="utf-8"))
                           for name in ("manifest.json", "run_results.json")))
    except (OSError, ValueError, TypeError, AttributeError, KeyError) as error:
        parser.error(f"Cannot interpret dbt artifacts: {error}")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
