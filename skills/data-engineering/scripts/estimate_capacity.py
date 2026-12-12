#!/usr/bin/env python3
"""Capacity math for a data pipeline — throughput, storage, files, and backfill at 1x to 1000x.

Every input is explicit; the script assumes no vendor limits. Pass the constraints you know
(stream partitions and their sustained write capacity, measured processing throughput, the
batch window) and it reports which one breaks first at each growth factor.

Example:
  estimate_capacity.py --records-per-day 86400000 --avg-record-bytes 500 \\
      --stream-partitions 12 --partition-write-mibps 5 --processing-mibps 40 \\
      --batch-window-hours 2 --backfill-days 90 --backfill-hours 12
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Optional

SECONDS_PER_DAY = 86_400
MIB = 1024 ** 2
GIB = 1024 ** 3
TIB = 1024 ** 4


def positive(value: str) -> float:
    number = float(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return number


def nonnegative(value: str) -> float:
    number = float(value)
    if number < 0:
        raise argparse.ArgumentTypeError("must be zero or greater")
    return number


def factors(value: str) -> list[float]:
    try:
        result = [float(part) for part in value.split(",") if part.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("use comma-separated numbers, e.g. 1,10,100") from exc
    if not result or any(f <= 0 for f in result):
        raise argparse.ArgumentTypeError("factors must be positive")
    return result


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    workload = parser.add_argument_group("workload")
    workload.add_argument("--records-per-day", type=positive, required=True)
    workload.add_argument("--avg-record-bytes", type=positive, required=True, help="Logical (uncompressed) bytes")
    workload.add_argument("--peak-multiplier", type=positive, default=3.0, help="Peak rate ÷ average rate (default 3)")
    workload.add_argument("--headroom", type=nonnegative, default=0.40, help="Extra fraction on top of peak (default 0.40)")
    storage = parser.add_argument_group("storage")
    storage.add_argument("--retention-days", type=positive, default=30.0)
    storage.add_argument("--compression-ratio", type=positive, default=0.35,
                         help="Physical ÷ logical bytes; 0.35 means 65%% smaller on disk (default 0.35)")
    storage.add_argument("--replication-factor", type=positive, default=1.0)
    storage.add_argument("--target-file-mib", type=positive, default=256.0)
    storage.add_argument("--partitions-per-day", type=positive, default=1.0,
                         help="Table partitions written per day: 1 for daily, 24 for hourly (default 1)")
    constraints = parser.add_argument_group("constraints (optional; omit what you don't know)")
    constraints.add_argument("--stream-partitions", type=positive, help="Topic partitions or stream shards")
    constraints.add_argument("--partition-write-mibps", type=positive,
                             help="Sustained write capacity per partition or shard, in MiB/s, from your platform")
    constraints.add_argument("--processing-mibps", type=positive,
                             help="Measured logical MiB/s the pipeline sustains today")
    constraints.add_argument("--batch-window-hours", type=positive, help="Hours available for one daily batch run")
    backfill = parser.add_argument_group("backfill")
    backfill.add_argument("--backfill-days", type=nonnegative, default=0.0)
    backfill.add_argument("--backfill-hours", type=positive, default=24.0, help="Hours allowed for the backfill")
    parser.add_argument("--scale-factors", type=factors, default=[1.0, 10.0, 100.0, 1000.0])
    parser.add_argument("--format", choices=("json", "text", "markdown"), default="markdown")
    args = parser.parse_args(argv)
    if args.compression_ratio > 1:
        parser.error("--compression-ratio is physical/logical and should normally be <= 1")
    if bool(args.stream_partitions) != bool(args.partition_write_mibps):
        parser.error("--stream-partitions and --partition-write-mibps go together")
    return args


def scale_row(args: argparse.Namespace, factor: float) -> dict:
    records = args.records_per_day * factor
    logical_daily = records * args.avg_record_bytes
    physical_daily = logical_daily * args.compression_ratio * args.replication_factor
    avg_rps = records / SECONDS_PER_DAY
    peak_rps = avg_rps * args.peak_multiplier * (1 + args.headroom)
    peak_mibps = peak_rps * args.avg_record_bytes / MIB
    physical_per_partition_mib = physical_daily / args.partitions_per_day / MIB
    files_per_partition = max(1, math.ceil(physical_per_partition_mib / args.target_file_mib))
    row = {
        "factor": factor,
        "recordsPerDay": records,
        "averageRecordsPerSecond": round(avg_rps, 2),
        "peakRecordsPerSecondWithHeadroom": round(peak_rps, 2),
        "peakLogicalMiBPerSecondWithHeadroom": round(peak_mibps, 3),
        "logicalGiBPerDay": round(logical_daily / GIB, 3),
        "physicalGiBPerDay": round(physical_daily / GIB, 3),
        "retainedPhysicalTiB": round(physical_daily * args.retention_days / TIB, 3),
        "physicalMiBPerTablePartition": round(physical_per_partition_mib, 1),
        "filesPerTablePartitionAtTarget": files_per_partition,
        "breaks": [],
    }
    if physical_per_partition_mib < args.target_file_mib / 4:
        row["breaks"].append(
            f"table partitions hold {physical_per_partition_mib:.1f} MiB — far below the {args.target_file_mib:.0f} MiB "
            "file target; expect small files unless partitions are coarser"
        )
    if args.stream_partitions:
        per_partition = peak_mibps / args.stream_partitions
        row["peakMiBPerSecondPerStreamPartition"] = round(per_partition, 3)
        if per_partition > args.partition_write_mibps:
            needed = math.ceil(peak_mibps / args.partition_write_mibps)
            row["breaks"].append(
                f"stream partitions: {per_partition:.2f} MiB/s each exceeds {args.partition_write_mibps} MiB/s; "
                f"needs at least {needed} partitions (before key skew)"
            )
    if args.processing_mibps:
        if peak_mibps > args.processing_mibps:
            row["breaks"].append(
                f"processing: peak {peak_mibps:.1f} MiB/s exceeds measured {args.processing_mibps} MiB/s "
                "(continuous processing falls behind at peak)"
            )
        if args.batch_window_hours:
            batch_hours = logical_daily / MIB / args.processing_mibps / 3600
            row["dailyBatchHoursAtMeasuredThroughput"] = round(batch_hours, 2)
            if batch_hours > args.batch_window_hours:
                row["breaks"].append(
                    f"batch window: one day takes {batch_hours:.1f} h at {args.processing_mibps} MiB/s, "
                    f"window is {args.batch_window_hours} h"
                )
    return row


def backfill_estimate(args: argparse.Namespace) -> Optional[dict]:
    if not args.backfill_days:
        return None
    logical = args.records_per_day * args.avg_record_bytes * args.backfill_days
    seconds = args.backfill_hours * 3600
    required = logical / seconds / MIB
    result = {
        "days": args.backfill_days,
        "logicalTiB": round(logical / TIB, 3),
        "requiredLogicalMiBPerSecond": round(required, 2),
        "requiredRecordsPerSecond": round(args.records_per_day * args.backfill_days / seconds, 1),
        "note": "Excludes retries, reads of upstream data, and downstream write limits; add measured efficiency.",
    }
    if args.processing_mibps:
        result["hoursAtMeasuredThroughput"] = round(logical / MIB / args.processing_mibps / 3600, 1)
        result["fitsWindow"] = required <= args.processing_mibps
    return result


def estimate(args: argparse.Namespace) -> dict:
    scales = [scale_row(args, f) for f in args.scale_factors]
    first_break = next((row for row in scales if row["breaks"]), None)
    return {
        "inputs": {k: v for k, v in vars(args).items() if k not in ("format",) and v is not None},
        "scales": scales,
        "firstBreakingFactor": first_break["factor"] if first_break else None,
        "backfill": backfill_estimate(args),
        "notes": [
            "Peak includes the peak multiplier and headroom; averages hide peaks.",
            "Constraints come from your inputs; the script assumes no platform limits.",
            "Key skew concentrates load on single partitions — check the hottest key, not just the average.",
        ],
    }


def human(value: float) -> str:
    for unit, size in (("TiB", 1024 ** 4), ("GiB", 1024 ** 3), ("MiB", 1024 ** 2)):
        if value >= size:
            return f"{value / size:.1f} {unit}"
    return f"{value:.0f} B"


def render_markdown(result: dict) -> str:
    lines = ["| Scale | Records/day | Peak rec/s | Peak MiB/s | Physical/day | Retained | MiB per table partition | What breaks |",
             "|---|---|---|---|---|---|---|---|"]
    for row in result["scales"]:
        lines.append(
            f"| {row['factor']:g}× | {row['recordsPerDay']:,.0f} | {row['peakRecordsPerSecondWithHeadroom']:,.0f} | "
            f"{row['peakLogicalMiBPerSecondWithHeadroom']:,.2f} | {row['physicalGiBPerDay']:,.1f} GiB | "
            f"{row['retainedPhysicalTiB']:,.2f} TiB | {row['physicalMiBPerTablePartition']:,.0f} | "
            f"{'; '.join(row['breaks']) or 'nothing (with given constraints)'} |"
        )
    if result["firstBreakingFactor"] is not None:
        lines.append(f"\nFirst factor with a breaking constraint: **{result['firstBreakingFactor']:g}×**.")
    if result["backfill"]:
        b = result["backfill"]
        line = (f"\nBackfill of {b['days']:g} days: {b['logicalTiB']} TiB logical, needs "
                f"{b['requiredLogicalMiBPerSecond']} MiB/s to finish in the window")
        if "hoursAtMeasuredThroughput" in b:
            line += f"; at measured throughput it takes {b['hoursAtMeasuredThroughput']} h"
        lines.append(line + ".")
    lines.extend(f"\n_{note}_" for note in result["notes"])
    return "\n".join(lines) + "\n"


def render_text(result: dict) -> str:
    lines = []
    for row in result["scales"]:
        lines.append(f"{row['factor']:g}x: peak {row['peakLogicalMiBPerSecondWithHeadroom']} MiB/s, "
                     f"{row['physicalGiBPerDay']} GiB/day physical, breaks: {'; '.join(row['breaks']) or 'none'}")
    if result["backfill"]:
        lines.append(f"backfill: {result['backfill']['requiredLogicalMiBPerSecond']} MiB/s required")
    return "\n".join(lines) + "\n"


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_args(argv)
    result = estimate(args)
    if args.format == "json":
        sys.stdout.write(json.dumps(result, indent=2) + "\n")
    elif args.format == "text":
        sys.stdout.write(render_text(result))
    else:
        sys.stdout.write(render_markdown(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
