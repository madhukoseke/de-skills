#!/usr/bin/env python3
"""Summarize a Spark event log: where time went, skew, spill, shuffle, GC, failures, executor loss.

Reads plain, gzip (.gz), and zstd (.zst, .zstd) event logs — a single file or a rolling
event-log directory (eventlog_v2_<app-id>/events_<n>_<app-id>[.zstd]). Reads files only;
never contacts a cluster. Flags are heuristics to direct attention, not verdicts.

Examples:
  spark_eventlog_summary.py /tmp/spark-events/eventlog_v2_app-20261007-0001
  spark_eventlog_summary.py app-20261007-0001.zstd --top 5
  spark_eventlog_summary.py events.json --format json
"""

from __future__ import annotations

import argparse
import gzip
import io
import json
import re
import shutil
import subprocess
import sys
import zlib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO, Any, Iterator, Optional

MIB = 1024 ** 2

CONFIG_KEYS = (
    "spark.sql.adaptive.enabled",
    "spark.sql.adaptive.skewJoin.enabled",
    "spark.sql.adaptive.coalescePartitions.enabled",
    "spark.sql.adaptive.advisoryPartitionSizeInBytes",
    "spark.sql.shuffle.partitions",
    "spark.sql.autoBroadcastJoinThreshold",
    "spark.sql.files.maxPartitionBytes",
    "spark.sql.sources.partitionOverwriteMode",
    "spark.executor.instances",
    "spark.executor.cores",
    "spark.executor.memory",
    "spark.executor.memoryOverhead",
    "spark.executor.pyspark.memory",
    "spark.driver.memory",
    "spark.memory.fraction",
    "spark.dynamicAllocation.enabled",
    "spark.speculation",
    "spark.serializer",
)

UNSUPPORTED_CODECS = (".lz4", ".snappy", ".lzf")


class EventLogError(Exception):
    """Raised when the event log cannot be located or decoded."""


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------


def _event_file_index(path: Path) -> int:
    match = re.match(r"events_(\d+)_", path.name)
    return int(match.group(1)) if match else 0


def resolve_event_files(path: Path) -> list[Path]:
    """Return event-log files in order: a single file, or a rolling directory's events_* files."""
    if path.is_file():
        return [path]
    if not path.is_dir():
        raise EventLogError(f"{path} does not exist")
    rolling = sorted(path.glob("events_*"), key=_event_file_index)
    if rolling:
        return rolling
    nested = sorted(p for p in path.iterdir() if p.is_dir() and p.name.startswith("eventlog_v2_"))
    if len(nested) == 1:
        return resolve_event_files(nested[0])
    if len(nested) > 1:
        names = ", ".join(p.name for p in nested[:5])
        raise EventLogError(f"{path} holds several applications ({names}); pass one of them")
    raise EventLogError(f"no event-log files found in {path}")


def _codec_suffix(path: Path) -> str:
    name = path.name[: -len(".inprogress")] if path.name.endswith(".inprogress") else path.name
    for suffix in (".gz", ".zst", ".zstd") + UNSUPPORTED_CODECS:
        if name.endswith(suffix):
            return suffix
    return ""


class _ZstdFrames(io.RawIOBase):
    """Decompress consecutive zstd frames, and fail when the last one is cut short.

    The zstandard package's own stream reader ends quietly on truncated input.
    """

    def __init__(self, raw: IO[bytes], module: Any) -> None:
        self._raw, self._module = raw, module
        self._frame: Any = None
        self._pending = b""

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: Any) -> int:
        while not self._pending:
            data = self._frame.unused_data if self._frame is not None and self._frame.eof else b""
            data = data or self._raw.read(1 << 17)
            if not data:
                if self._frame is not None and not self._frame.eof:
                    raise EOFError("the zstd data ends part-way through a frame")
                return 0
            if self._frame is None or self._frame.eof:
                self._frame = self._module.ZstdDecompressor().decompressobj()
            try:
                self._pending = self._frame.decompress(data)
            except self._module.ZstdError as exc:
                raise ValueError(f"corrupt zstd data: {exc}") from exc
        size = min(len(buffer), len(self._pending))
        buffer[:size], self._pending = self._pending[:size], self._pending[size:]
        return size


def _zstd_lines(path: Path) -> Iterator[str]:
    try:  # Python 3.14+
        from compression import zstd as std_zstd  # type: ignore[import-not-found]
    except ImportError:
        pass
    else:
        with std_zstd.open(path, "rb") as raw:
            try:
                yield from io.TextIOWrapper(raw, encoding="utf-8", errors="replace")
            except std_zstd.ZstdError as exc:
                raise ValueError(f"corrupt zstd data: {exc}") from exc
        return
    try:
        import zstandard  # type: ignore[import-not-found]
    except ImportError:
        pass
    else:
        with path.open("rb") as fh:
            reader = io.BufferedReader(_ZstdFrames(fh, zstandard), 1 << 17)
            yield from io.TextIOWrapper(reader, encoding="utf-8", errors="replace")
        return
    binary = shutil.which("zstd")
    if binary:
        proc = subprocess.Popen([binary, "-dc", str(path)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        assert proc.stdout is not None
        try:
            yield from io.TextIOWrapper(proc.stdout, encoding="utf-8", errors="replace")
        finally:
            proc.stdout.close()
            proc.wait()
        if proc.returncode:
            raise ValueError(f"zstd exited with code {proc.returncode}; the data is truncated or corrupt")
        return
    raise EventLogError(
        f"{path.name} is zstd-compressed. Install the `zstandard` Python package or the `zstd` CLI, "
        "use Python 3.14+, or decompress it first with `zstd -d`."
    )


def iter_lines(path: Path) -> Iterator[str]:
    suffix = _codec_suffix(path)
    if suffix in UNSUPPORTED_CODECS:
        raise EventLogError(
            f"{path.name} uses Spark's {suffix[1:]} codec, which standard tools cannot decode. "
            "Use the History Server REST API (/api/v1/applications/<app-id>/stages?withSummaries=true) "
            "or rerun with spark.eventLog.compression.codec=zstd."
        )
    if suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8", errors="replace") as fh:
            yield from fh
    elif suffix in (".zst", ".zstd"):
        yield from _zstd_lines(path)
    else:
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            yield from fh


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------


def percentile(sorted_values: list[float], q: float) -> float:
    """Linear-interpolated percentile of an already sorted list (q between 0 and 1)."""
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    position = (len(sorted_values) - 1) * q
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    fraction = position - lower
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * fraction


def _normalize_reason(text: str, limit: int = 160) -> str:
    collapsed = re.sub(r"\s+", " ", text or "").strip()
    collapsed = re.sub(r"\d+(\.\d+)?", "#", collapsed)
    return collapsed[:limit] if collapsed else "(no reason given)"


def describe_task_failure(reason: dict, normalize: bool = True) -> str:
    kind = reason.get("Reason", "Unknown")
    if kind == "ExceptionFailure":
        detail = f"{reason.get('Class Name', '')}: {reason.get('Description', '')}"
    elif kind == "ExecutorLostFailure":
        detail = reason.get("Loss Reason", "")
    elif kind == "TaskKilled":
        detail = reason.get("Kill Reason", "")
    elif kind == "FetchFailed":
        detail = reason.get("Message", "")
    else:
        detail = ""
    if not detail:
        return kind
    text = _normalize_reason(detail, 140) if normalize else re.sub(r"\s+", " ", detail).strip()[:300]
    return f"{kind}: {text}"


@dataclass
class StageStats:
    stage_id: int
    attempt: int
    name: str = ""
    num_tasks: int = 0
    submission_ms: Optional[int] = None
    completion_ms: Optional[int] = None
    failure_reason: Optional[str] = None
    durations_ms: list = field(default_factory=list)
    shuffle_read_per_task: list = field(default_factory=list)
    input_per_task: list = field(default_factory=list)
    run_ms: int = 0
    gc_ms: int = 0
    input_bytes: int = 0
    output_bytes: int = 0
    shuffle_read_bytes: int = 0
    shuffle_write_bytes: int = 0
    memory_spill_bytes: int = 0
    disk_spill_bytes: int = 0
    peak_execution_memory_max: int = 0
    failed_tasks: int = 0
    killed_tasks: int = 0
    speculative_tasks: int = 0
    first_launch_ms: Optional[int] = None
    last_finish_ms: Optional[int] = None
    slowest_task: Optional[dict] = None
    failure_reasons: Counter = field(default_factory=Counter)

    @property
    def duration_ms(self) -> int:
        if self.submission_ms is not None and self.completion_ms is not None:
            return max(0, self.completion_ms - self.submission_ms)
        if self.first_launch_ms is not None and self.last_finish_ms is not None:
            return max(0, self.last_finish_ms - self.first_launch_ms)
        return 0


@dataclass
class Summary:
    app_name: str = ""
    app_id: str = ""
    spark_version: str = ""
    start_ms: Optional[int] = None
    end_ms: Optional[int] = None
    config: dict = field(default_factory=dict)
    stages: dict = field(default_factory=dict)
    jobs: int = 0
    failed_jobs: int = 0
    executors_added: int = 0
    executor_removals: Counter = field(default_factory=Counter)
    removal_examples: dict = field(default_factory=dict)
    tasks: int = 0
    failed_tasks: int = 0
    task_failures: Counter = field(default_factory=Counter)
    task_failure_examples: dict = field(default_factory=dict)
    malformed_lines: int = 0
    events: int = 0
    warnings: list = field(default_factory=list)


def _stage(summary: Summary, stage_id: int, attempt: int) -> StageStats:
    key = (stage_id, attempt)
    if key not in summary.stages:
        summary.stages[key] = StageStats(stage_id=stage_id, attempt=attempt)
    return summary.stages[key]


def _apply_stage_info(summary: Summary, info: dict) -> None:
    stage = _stage(summary, int(info.get("Stage ID", -1)), int(info.get("Stage Attempt ID", 0)))
    stage.name = info.get("Stage Name") or stage.name
    stage.num_tasks = int(info.get("Number of Tasks") or stage.num_tasks)
    if info.get("Submission Time") is not None:
        stage.submission_ms = int(info["Submission Time"])
    if info.get("Completion Time") is not None:
        stage.completion_ms = int(info["Completion Time"])
    if info.get("Failure Reason"):
        stage.failure_reason = info["Failure Reason"]


def _apply_task_end(summary: Summary, event: dict) -> None:
    stage = _stage(summary, int(event.get("Stage ID", -1)), int(event.get("Stage Attempt ID", 0)))
    info = event.get("Task Info") or {}
    metrics = event.get("Task Metrics") or {}
    reason = event.get("Task End Reason") or {"Reason": "Success"}
    summary.tasks += 1

    launch, finish = info.get("Launch Time"), info.get("Finish Time")
    if launch is not None and finish:
        duration = max(0, int(finish) - int(launch))
        stage.durations_ms.append(duration)
        stage.first_launch_ms = launch if stage.first_launch_ms is None else min(stage.first_launch_ms, launch)
        stage.last_finish_ms = finish if stage.last_finish_ms is None else max(stage.last_finish_ms, finish)
        if stage.slowest_task is None or duration > stage.slowest_task["duration_ms"]:
            stage.slowest_task = {
                "duration_ms": duration,
                "task_id": info.get("Task ID"),
                "executor_id": info.get("Executor ID"),
                "host": info.get("Host"),
            }

    shuffle_read = metrics.get("Shuffle Read Metrics") or {}
    shuffle_write = metrics.get("Shuffle Write Metrics") or {}
    input_metrics = metrics.get("Input Metrics") or {}
    output_metrics = metrics.get("Output Metrics") or {}
    read_bytes = int(shuffle_read.get("Remote Bytes Read", 0)) + int(shuffle_read.get("Local Bytes Read", 0))
    input_bytes = int(input_metrics.get("Bytes Read", 0))

    stage.run_ms += int(metrics.get("Executor Run Time", 0))
    stage.gc_ms += int(metrics.get("JVM GC Time", 0))
    stage.memory_spill_bytes += int(metrics.get("Memory Bytes Spilled", 0))
    stage.disk_spill_bytes += int(metrics.get("Disk Bytes Spilled", 0))
    stage.peak_execution_memory_max = max(stage.peak_execution_memory_max, int(metrics.get("Peak Execution Memory", 0)))
    stage.shuffle_read_bytes += read_bytes
    stage.shuffle_write_bytes += int(shuffle_write.get("Shuffle Bytes Written", 0))
    stage.input_bytes += input_bytes
    stage.output_bytes += int(output_metrics.get("Bytes Written", 0))
    if metrics:
        stage.shuffle_read_per_task.append(read_bytes)
        stage.input_per_task.append(input_bytes)
    if info.get("Speculative"):
        stage.speculative_tasks += 1

    kind = reason.get("Reason", "Success")
    if info.get("Killed") or kind == "TaskKilled":
        stage.killed_tasks += 1
    elif info.get("Failed") or kind not in ("Success", "Resubmitted"):
        stage.failed_tasks += 1
        summary.failed_tasks += 1
        description = describe_task_failure(reason)
        stage.failure_reasons[description] += 1
        summary.task_failures[description] += 1
        summary.task_failure_examples.setdefault(description, describe_task_failure(reason, normalize=False))


def _apply_environment(summary: Summary, event: dict) -> None:
    props = event.get("Spark Properties") or {}
    if isinstance(props, list):  # older logs store [key, value] pairs
        props = {pair[0]: pair[1] for pair in props if isinstance(pair, (list, tuple)) and len(pair) == 2}
    for key in CONFIG_KEYS:
        if key in props:
            summary.config[key] = props[key]


def summarize(paths: list[Path]) -> Summary:
    summary = Summary()
    for path in paths:
        try:
            for line in iter_lines(path):
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    event = None
                if not isinstance(event, dict):
                    summary.malformed_lines += 1
                    continue
                summary.events += 1
                _apply_event(summary, event)
        except EventLogError:
            raise
        except (OSError, EOFError, ValueError, zlib.error) as exc:  # truncated in-progress logs
            summary.warnings.append(f"stopped reading {path.name} early: {exc}")
    return summary


def _apply_event(summary: Summary, event: dict) -> None:
    name = event.get("Event", "")
    if name == "SparkListenerTaskEnd":
        _apply_task_end(summary, event)
    elif name in ("SparkListenerStageSubmitted", "SparkListenerStageCompleted"):
        _apply_stage_info(summary, event.get("Stage Info") or {})
    elif name == "SparkListenerLogStart":
        summary.spark_version = event.get("Spark Version", "")
    elif name == "SparkListenerApplicationStart":
        summary.app_name = event.get("App Name", "")
        summary.app_id = event.get("App ID", "")
        summary.start_ms = event.get("Timestamp")
    elif name == "SparkListenerApplicationEnd":
        summary.end_ms = event.get("Timestamp")
    elif name == "SparkListenerEnvironmentUpdate":
        _apply_environment(summary, event)
    elif name == "SparkListenerJobStart":
        summary.jobs += 1
    elif name == "SparkListenerJobEnd":
        result = (event.get("Job Result") or {}).get("Result", "")
        if result and result != "JobSucceeded":
            summary.failed_jobs += 1
    elif name == "SparkListenerExecutorAdded":
        summary.executors_added += 1
    elif name == "SparkListenerExecutorRemoved":
        reason = _normalize_reason(event.get("Removed Reason", ""))
        summary.executor_removals[reason] += 1
        summary.removal_examples.setdefault(reason, (event.get("Removed Reason") or "")[:300])


# ---------------------------------------------------------------------------
# Analysis and rendering
# ---------------------------------------------------------------------------


def stage_report(stage: StageStats, args: argparse.Namespace) -> dict:
    durations = sorted(stage.durations_ms)
    p50, p95 = percentile(durations, 0.5), percentile(durations, 0.95)
    longest = durations[-1] if durations else 0
    duration_skew = (longest / p50) if p50 > 0 else None

    data_per_task = stage.shuffle_read_per_task if stage.shuffle_read_bytes else stage.input_per_task
    data_sorted = sorted(data_per_task)
    data_median = percentile(data_sorted, 0.5)
    data_skew = (data_sorted[-1] / data_median) if data_sorted and data_median > 0 else None
    gc_share = (stage.gc_ms / stage.run_ms) if stage.run_ms else 0.0

    flags = []
    if duration_skew is not None and duration_skew >= args.skew_threshold and longest >= args.min_tail_seconds * 1000:
        if data_skew is not None and data_skew >= args.skew_threshold:
            flags.append(f"DATA-SKEW: slowest task {duration_skew:.0f}x the median, with {data_skew:.0f}x the median data")
        else:
            flags.append(f"STRAGGLER: slowest task {duration_skew:.0f}x the median with similar data (check its host)")
    if stage.disk_spill_bytes > 0:
        flags.append(f"SPILL: {fmt_bytes(stage.disk_spill_bytes)} to disk")
    if gc_share >= args.gc_threshold:
        flags.append(f"GC: {gc_share:.0%} of executor run time")
    if stage.failed_tasks:
        flags.append(f"FAILED-TASKS: {stage.failed_tasks}")
    if stage.attempt > 0:
        flags.append(f"RETRY: stage attempt {stage.attempt}")
    if stage.failure_reason:
        flags.append("STAGE-FAILED: " + _normalize_reason(stage.failure_reason, 120))

    return {
        "stage_id": stage.stage_id,
        "attempt": stage.attempt,
        "name": stage.name,
        "duration_ms": stage.duration_ms,
        "tasks_seen": len(stage.durations_ms),
        "num_tasks": stage.num_tasks,
        "task_ms_p50": round(p50),
        "task_ms_p95": round(p95),
        "task_ms_max": longest,
        "duration_skew_ratio": round(duration_skew, 1) if duration_skew else None,
        "data_skew_ratio": round(data_skew, 1) if data_skew else None,
        "input_bytes": stage.input_bytes,
        "output_bytes": stage.output_bytes,
        "shuffle_read_bytes": stage.shuffle_read_bytes,
        "shuffle_write_bytes": stage.shuffle_write_bytes,
        "memory_spill_bytes": stage.memory_spill_bytes,
        "disk_spill_bytes": stage.disk_spill_bytes,
        "peak_execution_memory_max": stage.peak_execution_memory_max,
        "gc_share": round(gc_share, 3),
        "failed_tasks": stage.failed_tasks,
        "killed_tasks": stage.killed_tasks,
        "speculative_tasks": stage.speculative_tasks,
        "slowest_task": stage.slowest_task,
        "failure_reasons": dict(stage.failure_reasons.most_common(5)),
        "flags": flags,
    }


def build_report(summary: Summary, args: argparse.Namespace) -> dict:
    stages = [stage_report(s, args) for s in summary.stages.values()]
    stages.sort(key=lambda s: s["duration_ms"], reverse=True)
    total_stage_ms = sum(s["duration_ms"] for s in stages) or 1
    for s in stages:
        s["share_of_stage_time"] = round(s["duration_ms"] / total_stage_ms, 3)
    app_ms = (summary.end_ms - summary.start_ms) if summary.start_ms and summary.end_ms else None
    return {
        "application": {
            "name": summary.app_name,
            "id": summary.app_id,
            "spark_version": summary.spark_version,
            "duration_ms": app_ms,
            "jobs": summary.jobs,
            "failed_jobs": summary.failed_jobs,
            "stages": len(stages),
            "tasks": summary.tasks,
            "failed_tasks": summary.failed_tasks,
            "executors_added": summary.executors_added,
            "executors_removed": sum(summary.executor_removals.values()),
        },
        "config": summary.config,
        "executor_removals": [
            {"reason": reason, "count": count, "example": summary.removal_examples.get(reason, "")}
            for reason, count in summary.executor_removals.most_common(10)
        ],
        "task_failures": [
            {"reason": r, "count": c, "example": summary.task_failure_examples.get(r, r)}
            for r, c in summary.task_failures.most_common(10)
        ],
        "top_stages": stages[: args.top],
        "flagged_stages_beyond_top": [
            {"stage_id": s["stage_id"], "attempt": s["attempt"], "flags": s["flags"]}
            for s in stages[args.top :]
            if s["flags"]
        ],
        "parse": {"events": summary.events, "malformed_lines": summary.malformed_lines, "warnings": summary.warnings},
        "notes": [
            "Flags are heuristics (thresholds are CLI options); confirm with the Spark UI or the physical plan.",
            "Stage time is wall-clock from submission to completion; stages can overlap.",
        ],
    }


def fmt_bytes(value: Optional[float]) -> str:
    if not value:
        return "0"
    units = ["B", "KiB", "MiB", "GiB", "TiB", "PiB"]
    size, unit = float(value), 0
    while size >= 1024 and unit < len(units) - 1:
        size /= 1024
        unit += 1
    return f"{size:.0f} {units[unit]}" if unit == 0 else f"{size:.1f} {units[unit]}"


def fmt_ms(value: Optional[float]) -> str:
    if value is None:
        return "—"
    seconds = value / 1000
    if seconds < 60:
        return f"{seconds:.1f} s"
    minutes = seconds / 60
    return f"{minutes:.1f} min" if minutes < 60 else f"{minutes / 60:.1f} h"


def render_markdown(report: dict) -> str:
    app = report["application"]
    lines = [f"# Spark event log summary — {app['name'] or 'unknown app'} ({app['id'] or 'no app id'})", ""]
    lines.append(
        f"Spark {app['spark_version'] or '?'} · duration {fmt_ms(app['duration_ms'])} · jobs {app['jobs']} "
        f"({app['failed_jobs']} failed) · stages {app['stages']} · tasks {app['tasks']} "
        f"({app['failed_tasks']} failed) · executors added {app['executors_added']}, removed {app['executors_removed']}"
    )
    lines.append("")
    if report["config"]:
        lines.append("## Effective configuration (from the log)")
        lines.append("")
        for key, value in report["config"].items():
            lines.append(f"- `{key}` = `{value}`")
        lines.append("")

    lines.append("## Slowest stages")
    lines.append("")
    lines.append("| Stage | Name | Time | Share | Tasks | Task p50 / p95 / max | Input | Shuffle read | Shuffle write | Spill (disk) | GC | Flags |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s in report["top_stages"]:
        name = (s["name"] or "").replace("|", "/")[:48]
        lines.append(
            f"| {s['stage_id']}.{s['attempt']} | {name} | {fmt_ms(s['duration_ms'])} | {s['share_of_stage_time']:.0%} | "
            f"{s['tasks_seen']} | {fmt_ms(s['task_ms_p50'])} / {fmt_ms(s['task_ms_p95'])} / {fmt_ms(s['task_ms_max'])} | "
            f"{fmt_bytes(s['input_bytes'])} | {fmt_bytes(s['shuffle_read_bytes'])} | {fmt_bytes(s['shuffle_write_bytes'])} | "
            f"{fmt_bytes(s['disk_spill_bytes'])} | {s['gc_share']:.0%} | {'; '.join(s['flags']) or '—'} |"
        )
    lines.append("")

    flagged = [s for s in report["top_stages"] if s["flags"]]
    if flagged:
        lines.append("## What stands out")
        lines.append("")
        for s in flagged:
            slow = s["slowest_task"] or {}
            where = f" Slowest task {slow.get('task_id')} on executor {slow.get('executor_id')} ({slow.get('host')})." if slow else ""
            lines.append(f"- **Stage {s['stage_id']}.{s['attempt']}** — {'; '.join(s['flags'])}.{where}")
            for reason, count in s["failure_reasons"].items():
                lines.append(f"  - {count}× {reason}")
        lines.append("")
    if report["flagged_stages_beyond_top"]:
        lines.append("Other flagged stages: " + ", ".join(
            f"{s['stage_id']}.{s['attempt']} ({'; '.join(s['flags'])})" for s in report["flagged_stages_beyond_top"]
        ))
        lines.append("")

    if report["executor_removals"]:
        lines.append("## Executor removals")
        lines.append("")
        for item in report["executor_removals"]:
            lines.append(f"- {item['count']}× {item['example'] or item['reason']}")
        lines.append("")
    if report["task_failures"]:
        lines.append("## Task failures")
        lines.append("")
        for item in report["task_failures"]:
            lines.append(f"- {item['count']}× {item['example']}")
        lines.append("")

    parse = report["parse"]
    lines.append(f"_Parsed {parse['events']} events; {parse['malformed_lines']} malformed lines skipped._")
    for warning in parse["warnings"]:
        lines.append(f"_Warning: {warning}_")
    for note in report["notes"]:
        lines.append(f"_{note}_")
    return "\n".join(lines) + "\n"


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("path", help="Event-log file, rolling event-log directory, or a directory holding one")
    parser.add_argument("--top", type=int, default=10, help="Number of slowest stages to show (default 10)")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--skew-threshold", type=float, default=5.0,
                        help="Flag a stage when its slowest task exceeds this multiple of the median (default 5.0)")
    parser.add_argument("--min-tail-seconds", type=float, default=30.0,
                        help="Ignore skew whose slowest task is shorter than this (default 30)")
    parser.add_argument("--gc-threshold", type=float, default=0.10,
                        help="Flag stages whose GC time exceeds this share of executor run time (default 0.10)")
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_args(argv)
    try:
        files = resolve_event_files(Path(args.path))
        summary = summarize(files)
    except EventLogError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if summary.events == 0:
        print("error: no Spark events found — is this an event log?", file=sys.stderr)
        return 1
    report = build_report(summary, args)
    if args.format == "json":
        json.dump(report, sys.stdout, indent=2)
        sys.stdout.write("\n")
    else:
        sys.stdout.write(render_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
