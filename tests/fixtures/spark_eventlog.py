"""Synthetic Spark event logs for tests and eval fixtures.

Field names follow Spark's JsonProtocol. The default scenario is a nightly orders job:
stage 3 is a skewed sort-merge join (one task holds a hot key), stage 4 spills, and one
executor is lost to a YARN memory kill.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

MIB = 1024 ** 2
GIB = 1024 ** 3
APP_START = 1_791_331_200_000  # 2026-10-07T00:00:00Z in epoch milliseconds


def _task_end(stage_id, task_id, launch, duration_ms, executor, *, shuffle_read=0, shuffle_write=0,
              input_bytes=0, output_bytes=0, gc_ms=0, mem_spill=0, disk_spill=0, reason=None, attempt=0):
    failed = reason is not None and reason.get("Reason") not in ("Success", "TaskKilled")
    return {
        "Event": "SparkListenerTaskEnd",
        "Stage ID": stage_id,
        "Stage Attempt ID": attempt,
        "Task Type": "ShuffleMapTask",
        "Task End Reason": reason or {"Reason": "Success"},
        "Task Info": {
            "Task ID": task_id,
            "Index": task_id,
            "Attempt": 0,
            "Partition ID": task_id,
            "Launch Time": launch,
            "Executor ID": str(executor),
            "Host": f"ip-10-0-0-{10 + executor}.ec2.internal",
            "Locality": "PROCESS_LOCAL",
            "Speculative": False,
            "Getting Result Time": 0,
            "Finish Time": launch + duration_ms,
            "Failed": failed,
            "Killed": False,
            "Accumulables": [],
        },
        "Task Metrics": {
            "Executor Deserialize Time": 5,
            "Executor Deserialize CPU Time": 3,
            "Executor Run Time": max(0, duration_ms - 20),
            "Executor CPU Time": max(0, duration_ms - 40) * 1_000_000,
            "Peak Execution Memory": min(shuffle_read, 512 * MIB),
            "Result Size": 2_048,
            "JVM GC Time": gc_ms,
            "Result Serialization Time": 1,
            "Memory Bytes Spilled": mem_spill,
            "Disk Bytes Spilled": disk_spill,
            "Shuffle Read Metrics": {
                "Remote Blocks Fetched": 10,
                "Local Blocks Fetched": 2,
                "Fetch Wait Time": 3,
                "Remote Bytes Read": int(shuffle_read * 0.8),
                "Remote Bytes Read To Disk": 0,
                "Local Bytes Read": shuffle_read - int(shuffle_read * 0.8),
                "Total Records Read": shuffle_read // 120,
            },
            "Shuffle Write Metrics": {
                "Shuffle Bytes Written": shuffle_write,
                "Shuffle Write Time": 1_000_000,
                "Shuffle Records Written": shuffle_write // 120,
            },
            "Input Metrics": {"Bytes Read": input_bytes, "Records Read": input_bytes // 100},
            "Output Metrics": {"Bytes Written": output_bytes, "Records Written": output_bytes // 100},
            "Updated Blocks": [],
        },
    }


def _stage_info(stage_id, name, num_tasks, submitted, completed=None, attempt=0, failure=None):
    info = {
        "Stage ID": stage_id,
        "Stage Attempt ID": attempt,
        "Stage Name": name,
        "Number of Tasks": num_tasks,
        "RDD Info": [],
        "Parent IDs": [],
        "Details": "",
        "Submission Time": submitted,
        "Accumulables": [],
    }
    if completed is not None:
        info["Completion Time"] = completed
    if failure:
        info["Failure Reason"] = failure
    return info


def build_events(seed: int = 7) -> list[dict]:
    """Return a full synthetic application as a list of event dicts."""
    rng = random.Random(seed)
    events: list[dict] = [
        {"Event": "SparkListenerLogStart", "Spark Version": "4.2.0"},
        {
            "Event": "SparkListenerEnvironmentUpdate",
            "JVM Information": {"Java Version": "17.0.12"},
            "Spark Properties": {
                "spark.app.name": "orders_nightly",
                "spark.sql.adaptive.enabled": "true",
                "spark.sql.adaptive.skewJoin.enabled": "true",
                "spark.sql.shuffle.partitions": "400",
                "spark.executor.memory": "16g",
                "spark.executor.cores": "4",
                "spark.executor.instances": "40",
            },
            "Hadoop Properties": {},
            "System Properties": {},
            "Metrics Properties": {},
            "Classpath Entries": {},
        },
        {"Event": "SparkListenerApplicationStart", "App Name": "orders_nightly",
         "App ID": "application_1791331200000_0042", "Timestamp": APP_START, "User": "etl"},
    ]
    for executor in range(1, 9):
        events.append({"Event": "SparkListenerExecutorAdded", "Timestamp": APP_START + 1_000,
                       "Executor ID": str(executor),
                       "Executor Info": {"Host": f"ip-10-0-0-{10 + executor}.ec2.internal", "Total Cores": 4}})
    events.append({"Event": "SparkListenerJobStart", "Job ID": 0, "Submission Time": APP_START + 2_000,
                   "Stage Infos": [], "Stage IDs": [1, 2, 3, 4], "Properties": {}})

    task_id = 0
    clock = APP_START + 5_000

    # Stages 1 and 2: balanced scans of orders and customers.
    for stage_id, name, tasks, per_task_input in ((1, "scan orders at etl_orders.py:41", 400, 300 * MIB),
                                                 (2, "scan customers at etl_orders.py:44", 40, 120 * MIB)):
        events.append({"Event": "SparkListenerStageSubmitted",
                       "Stage Info": _stage_info(stage_id, name, tasks, clock)})
        for i in range(tasks):
            duration = rng.randint(14_000, 19_000)
            events.append(_task_end(stage_id, task_id, clock + (i % 32) * 50, duration, (i % 8) + 1,
                                    input_bytes=per_task_input, shuffle_write=per_task_input // 2,
                                    gc_ms=duration // 50))
            task_id += 1
        finished = clock + 4 * 19_000
        events.append({"Event": "SparkListenerStageCompleted",
                       "Stage Info": _stage_info(stage_id, name, tasks, clock, finished)})
        clock = finished + 1_000

    # Stage 3: sort-merge join with one hot partition (customer_id IS NULL) — data skew.
    stage3_start = clock
    events.append({"Event": "SparkListenerStageSubmitted",
                   "Stage Info": _stage_info(3, "join at etl_orders.py:88", 400, stage3_start)})
    for i in range(400):
        if i == 137:
            duration, read, mem_spill, disk_spill, gc = 51 * 60_000, int(61.4 * GIB), 96 * GIB, 38 * GIB, 234_000
        else:
            duration = rng.randint(11_000, 17_000)
            read, mem_spill, disk_spill, gc = rng.randint(90, 112) * MIB, 0, 0, duration // 60
        events.append(_task_end(3, task_id, stage3_start + (i % 32) * 40, duration, (i % 8) + 1,
                                shuffle_read=read, shuffle_write=read // 3, gc_ms=gc,
                                mem_spill=mem_spill, disk_spill=disk_spill))
        task_id += 1
    stage3_end = stage3_start + 51 * 60_000 + 2_000
    events.append({"Event": "SparkListenerStageCompleted",
                   "Stage Info": _stage_info(3, "join at etl_orders.py:88", 400, stage3_start, stage3_end)})

    # Executor 5 lost to a container memory kill while stage 4 runs; two tasks fail with it.
    clock = stage3_end + 1_000
    events.append({"Event": "SparkListenerStageSubmitted",
                   "Stage Info": _stage_info(4, "groupBy at etl_orders.py:97", 200, clock)})
    lost_reason = ("Container killed by YARN for exceeding physical memory limits. 18.3 GB of 18 GB physical "
                   "memory used. Consider boosting spark.executor.memoryOverhead.")
    for i in range(200):
        executor = (i % 8) + 1
        if executor == 5 and i < 16:
            reason = {"Reason": "ExecutorLostFailure", "Executor ID": "5", "Exit Caused By App": True,
                      "Loss Reason": lost_reason}
            events.append(_task_end(4, task_id, clock, 95_000, executor, shuffle_read=900 * MIB, reason=reason))
        else:
            events.append(_task_end(4, task_id, clock + (i % 32) * 30, rng.randint(70_000, 95_000), executor,
                                    shuffle_read=850 * MIB, output_bytes=200 * MIB, gc_ms=6_000,
                                    mem_spill=3 * GIB, disk_spill=1200 * MIB))
        task_id += 1
    events.append({"Event": "SparkListenerExecutorRemoved", "Timestamp": clock + 96_000, "Executor ID": "5",
                   "Removed Reason": lost_reason})
    stage4_end = clock + 4 * 95_000
    events.append({"Event": "SparkListenerStageCompleted",
                   "Stage Info": _stage_info(4, "groupBy at etl_orders.py:97", 200, clock, stage4_end)})
    events.append({"Event": "SparkListenerJobEnd", "Job ID": 0, "Completion Time": stage4_end,
                   "Job Result": {"Result": "JobSucceeded"}})
    events.append({"Event": "SparkListenerApplicationEnd", "Timestamp": stage4_end + 5_000})
    return events


def write_jsonl(events: list[dict], path: Path, *, malformed_line: bool = False) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for index, event in enumerate(events):
            fh.write(json.dumps(event) + "\n")
            if malformed_line and index == 3:
                fh.write("{this is not json\n")
    return path


def write_rolling(events: list[dict], directory: Path, app_id: str, parts: int = 3) -> Path:
    """Write events as a rolling directory with numeric file indexes (events_1_, events_2_, ... )."""
    directory.mkdir(parents=True, exist_ok=True)
    chunk = (len(events) + parts - 1) // parts
    for part in range(parts):
        index = part + 1 if part < 2 else 10  # exercise numeric (not lexical) ordering
        segment = events[part * chunk:(part + 1) * chunk]
        write_jsonl(segment, directory / f"events_{index}_{app_id}")
    (directory / f"appstatus_{app_id}").write_text("")
    return directory


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Write the synthetic Spark event log to a file.")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write_jsonl(build_events(), args.output)
    print(f"wrote {args.output}")
