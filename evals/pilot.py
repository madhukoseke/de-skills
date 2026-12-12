#!/usr/bin/env python3
"""Keep a private two-week tally and combine participant totals offline."""
import argparse
import csv
from datetime import date
import json
from pathlib import Path
import re
import secrets

CANDIDATE = "a66c184272132279cf4947aa194b83df26451f97"
ROOT = Path(__file__).resolve().parents[1]
CLIENTS = ("codex", "claude")
TASKS = ("wrong-data", "failure", "review", "other")
FLAGS = ("useful", "verified", "misleading", "unsafe")
FIELDS = ("date", "client", "task", "minutes", *FLAGS)
COUNTS = ("days", "attempts", "minutes", *CLIENTS, *TASKS, *FLAGS)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def private(path):
    require(not path.resolve().is_relative_to(ROOT), "Use a private location outside this checkout.")
    return path


def start(folder, today):
    private(folder).mkdir(parents=True, mode=0o700)
    metadata = dict(candidate=CANDIDATE, token=secrets.token_hex(16), start=today.isoformat())
    (folder / "study.json").write_text(json.dumps(metadata) + "\n")
    with (folder / "tally.csv").open("x", newline="") as f:
        csv.writer(f).writerow(FIELDS)


def export(folder, today):
    meta = json.loads(private(folder / "study.json").read_text())
    first = date.fromisoformat(meta["start"])
    require((today - first).days >= 14, "Wait until all 14 local calendar days have ended.")
    days = set()
    totals = dict.fromkeys(COUNTS, 0)
    with private(folder / "tally.csv").open(newline="") as f:
        rows = csv.DictReader(f)
        require(rows.fieldnames == list(FIELDS), "Restore the original tally header.")
        for row in rows:
            message = f"Check the fields on line {rows.line_num}."
            require(None not in row and None not in row.values(), message)
            day = date.fromisoformat(row["date"])
            require(0 <= (day - first).days < 14, message)
            require(row["client"] in CLIENTS and row["task"] in TASKS, message)
            require(row["minutes"].isdigit(), message)
            days.add(day)
            totals["attempts"] += 1
            totals["minutes"] += int(row["minutes"])
            totals[row["client"]] += 1
            totals[row["task"]] += 1
            for name in FLAGS:
                require(row[name] in ("0", "1"), message)
                totals[name] += int(row[name])
    totals["days"] = len(days)
    result = dict(candidate=meta["candidate"], token=meta["token"], **totals)
    validate(result)
    return result


def validate(row):
    require(set(row) == {"candidate", "token", *COUNTS}, "Unexpected report fields.")
    require(row["candidate"] == CANDIDATE and isinstance(row["token"], str)
            and re.fullmatch("[0-9a-f]{32}", row["token"]), "Invalid candidate or enrollment token.")
    require(all(type(row[k]) is int and row[k] >= 0 for k in COUNTS), "Invalid count.")
    n = row["attempts"]
    require(row["days"] <= min(n, 14) and bool(n) == bool(row["days"])
            and (n or not row["minutes"]) and all(row[k] <= n for k in FLAGS)
            and all(sum(row[k] for k in group) == n for group in [CLIENTS, TASKS]),
            "Inconsistent counts.")


def aggregate(folders):
    seen = set()
    totals = dict.fromkeys(COUNTS, 0)
    repeat = 0
    for folder in folders:
        files = sorted(private(folder).glob("*.json"))
        require(files, "Each team directory must contain participant JSON reports.")
        for path in files:
            row = json.loads(private(path).read_text())
            validate(row)
            require(row["token"] not in seen, "Repeated participant report. Count each person once.")
            seen.add(row["token"])
            repeat += row["days"] >= 3
            for k in COUNTS:
                totals[k] += row[k]
    return dict(candidate=CANDIDATE, pilot=dict(participants=len(seen), teams=len(folders),
                                                repeat_users=repeat), totals=totals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for command in ("start", "export"):
        sub.add_parser(command).add_argument("folder", type=Path)
    sub.add_parser("aggregate").add_argument("teams", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        if args.action == "start":
            start(args.folder, date.today())
            return
        report = export(args.folder, date.today()) if args.action == "export" else aggregate(args.teams)
        print(json.dumps(report, indent=2))
    except (ValueError, KeyError, OSError, TypeError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
