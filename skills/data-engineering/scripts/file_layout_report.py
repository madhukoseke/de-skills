#!/usr/bin/env python3
"""Report file sizes and small-file ratios per partition from a storage listing.

Reads a recursive listing — `aws s3 ls --recursive`, `gcloud storage ls -l -r` (or
`gsutil ls -l -r`), `hdfs dfs -ls -R` — or walks a local directory. It never contacts a
cloud service. Table-format metadata (`_delta_log/`, Iceberg `metadata/`, `_SUCCESS`,
`.crc`) is counted separately so it doesn't distort data-file statistics.

Examples:
  aws s3 ls --recursive s3://lake/orders/ > listing.txt
  file_layout_report.py listing.txt --target-mib 256
  file_layout_report.py /data/warehouse/orders --format json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Iterable, Optional

MIB = 1024 ** 2

S3_LINE = re.compile(r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\s+(\d+)\s+(.+)$")
GCS_LINE = re.compile(r"^\s*(\d+)\s+\d{4}-\d{2}-\d{2}T[\d:.]+Z?\s+(gs://\S.*)$")
HDFS_LINE = re.compile(r"^(-)[rwx-]{9}\S*\s+\S+\s+\S+\s+\S+\s+(\d+)\s+\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}\s+(.+)$")
METADATA_MARKERS = ("/_delta_log/", "/metadata/", "/_SUCCESS", "_committed_", "_started_", "/.hoodie/")
BUCKETS = ((1, "<1 MiB"), (8, "1–8 MiB"), (32, "8–32 MiB"), (128, "32–128 MiB"), (512, "128–512 MiB"),
           (1024, "512 MiB–1 GiB"), (math.inf, ">1 GiB"))


def parse_listing(lines: Iterable[str]) -> list[tuple[str, int]]:
    """Return (path, size_bytes) for file lines in any supported listing format."""
    files = []
    for raw in lines:
        line = raw.rstrip("\n")
        if not line.strip() or line.lstrip().startswith(("TOTAL", "Found ")) or line.endswith("/:"):
            continue
        for pattern, size_group, path_group in ((S3_LINE, 1, 2), (GCS_LINE, 1, 2), (HDFS_LINE, 2, 3)):
            match = pattern.match(line)
            if match:
                path = match.group(path_group).strip()
                if not path.endswith("/"):
                    files.append((path, int(match.group(size_group))))
                break
    return files


def walk_local(root: Path) -> list[tuple[str, int]]:
    files = []
    for current, _, names in os.walk(root):
        for name in names:
            path = Path(current) / name
            try:
                files.append((str(path), path.stat().st_size))
            except OSError:
                continue
    return files


def is_metadata(path: str) -> bool:
    normalized = "/" + path.lstrip("/")
    return any(marker in normalized for marker in METADATA_MARKERS) or normalized.endswith(".crc")


def percentile(values: list[int], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def analyze(files: list[tuple[str, int]], args: argparse.Namespace) -> dict:
    data = [(p, s) for p, s in files if not is_metadata(p)]
    metadata = [(p, s) for p, s in files if is_metadata(p)]
    sizes = [s for _, s in data]
    small_cutoff = args.small_mib * MIB
    target = args.target_mib * MIB

    histogram = {label: 0 for _, label in BUCKETS}
    for size in sizes:
        for upper, label in BUCKETS:
            if size / MIB < upper:
                histogram[label] += 1
                break

    partitions: dict[str, list[int]] = defaultdict(list)
    for path, size in data:
        partitions[path.rsplit("/", 1)[0] if "/" in path else "."].append(size)
    partition_rows = []
    for name, values in partitions.items():
        total = sum(values)
        partition_rows.append({
            "partition": name,
            "files": len(values),
            "bytes": total,
            "median_file_mib": round(percentile(values, 0.5) / MIB, 2),
            "small_files": sum(1 for v in values if v < small_cutoff),
            "files_after_compaction": max(1, math.ceil(total / target)),
        })
    partition_rows.sort(key=lambda r: r["files"], reverse=True)

    total_bytes = sum(sizes)
    small = sum(1 for s in sizes if s < small_cutoff)
    after = sum(r["files_after_compaction"] for r in partition_rows)
    partition_bytes = [r["bytes"] for r in partition_rows]
    flags = []
    if sizes and small / len(sizes) >= args.small_ratio_flag:
        flags.append(f"SMALL FILES: {small / len(sizes):.0%} of data files are under {args.small_mib:g} MiB")
    if partition_rows and percentile(partition_bytes, 0.5) < target / 4:
        flags.append(f"TINY PARTITIONS: median partition holds {percentile(partition_bytes, 0.5) / MIB:.1f} MiB, "
                     f"well below one {args.target_mib:g} MiB file — partitioning may be too fine")
    if len(partition_rows) > 1 and percentile(partition_bytes, 0.5) > 0 \
            and max(partition_bytes) > 10 * percentile(partition_bytes, 0.5):
        flags.append("SKEWED PARTITIONS: the largest partition is over 10× the median")
    return {
        "data_files": len(sizes),
        "data_bytes": total_bytes,
        "metadata_files": len(metadata),
        "file_size_mib": {
            "p10": round(percentile(sizes, 0.1) / MIB, 2),
            "p50": round(percentile(sizes, 0.5) / MIB, 2),
            "p90": round(percentile(sizes, 0.9) / MIB, 2),
            "mean": round(total_bytes / len(sizes) / MIB, 2) if sizes else 0,
        },
        "small_file_threshold_mib": args.small_mib,
        "small_files": small,
        "histogram": histogram,
        "partitions": len(partition_rows),
        "files_after_compaction_at_target": after,
        "target_file_mib": args.target_mib,
        "top_partitions_by_files": partition_rows[: args.top],
        "flags": flags,
        "notes": ["Partitions are taken as each file's parent directory.",
                  "Flags are heuristics; thresholds are CLI options."],
    }


def render_markdown(report: dict) -> str:
    lines = ["# File layout report", ""]
    lines.append(f"{report['data_files']:,} data files, {report['data_bytes'] / MIB / 1024:,.2f} GiB, "
                 f"{report['partitions']:,} partitions; {report['metadata_files']:,} metadata files excluded.")
    sizes = report["file_size_mib"]
    lines.append(f"File size (MiB): p10 {sizes['p10']}, median {sizes['p50']}, p90 {sizes['p90']}, mean {sizes['mean']}.")
    lines.append(f"Compacting to {report['target_file_mib']:g} MiB files would leave about "
                 f"{report['files_after_compaction_at_target']:,} files.")
    lines.append("")
    for flag in report["flags"]:
        lines.append(f"- **{flag}**")
    if report["flags"]:
        lines.append("")
    lines.append("| Size bucket | Files |")
    lines.append("|---|---|")
    for label, count in report["histogram"].items():
        lines.append(f"| {label} | {count:,} |")
    lines.append("")
    lines.append("| Partition (most files first) | Files | GiB | Median file MiB | Small files | Files after compaction |")
    lines.append("|---|---|---|---|---|---|")
    for row in report["top_partitions_by_files"]:
        lines.append(f"| {row['partition']} | {row['files']:,} | {row['bytes'] / MIB / 1024:,.3f} | "
                     f"{row['median_file_mib']} | {row['small_files']:,} | {row['files_after_compaction']:,} |")
    lines.append("")
    lines.extend(f"_{note}_" for note in report["notes"])
    return "\n".join(lines) + "\n"


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", help="Listing file, '-' for stdin, or a local directory")
    parser.add_argument("--target-mib", type=float, default=256.0, help="Target file size for compaction (default 256)")
    parser.add_argument("--small-mib", type=float, default=32.0, help="Files below this are 'small' (default 32)")
    parser.add_argument("--small-ratio-flag", type=float, default=0.5,
                        help="Flag when at least this share of files is small (default 0.5)")
    parser.add_argument("--top", type=int, default=15, help="Partitions to list (default 15)")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_args(argv)
    if args.source == "-":
        files = parse_listing(sys.stdin)
    elif Path(args.source).is_dir():
        files = walk_local(Path(args.source))
    elif Path(args.source).is_file():
        with open(args.source, encoding="utf-8", errors="replace") as fh:
            files = parse_listing(fh)
    else:
        print(f"error: {args.source} not found", file=sys.stderr)
        return 2
    if not files:
        print("error: no files recognized — is this an s3, gcloud/gsutil, or hdfs recursive listing?", file=sys.stderr)
        return 1
    report = analyze(files, args)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        sys.stdout.write(render_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
