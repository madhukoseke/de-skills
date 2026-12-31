#!/usr/bin/env python3
"""Stage blinded repair tickets or grade completed runs. Never calls a model."""
import argparse
import io
import itertools
import json
import math
from pathlib import Path
import secrets
import shutil
from statistics import median
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lab.run import CASES, assess

CLIENTS = ("codex", "claude")
ARMS = ("bare", "v6", "v7")
# Fixed by the published protocol in docs/evaluation.md. Lab cases added later stay out of the study.
NAMES = ("backfill", "cdc-delete", "fanout", "late-update", "local-day", "missing-orders", "missing-partition",
         "null-exclusion", "precision", "retry", "schema-drift", "stale-publish")
BASE = "3c9197b59461354f2249b9120d5226b5a7359324"
TRIGGERS = sorted(p.parent.name for p in (ROOT / "evals/trigger").glob("*/*/prompt.md"))


def prepare(dest):
    if dest.resolve().is_relative_to(ROOT):
        raise ValueError("Use a fresh directory outside the repository.")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if revision == BASE or subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        raise ValueError("Commit the candidate and use a clean checkout before staging trials.")
    old = subprocess.check_output(["git", "archive", "--format=zip", BASE, "skills/data-engineering"], cwd=ROOT)
    dest.mkdir(parents=True)
    with zipfile.ZipFile(io.BytesIO(old)) as archive:
        archive.extractall(dest / "v6")
    shutil.copytree(ROOT / "skills/data-engineering", dest / "v7/skills/data-engineering",
                    ignore=shutil.ignore_patterns("__pycache__"))
    assignments = list(itertools.product(CLIENTS, ARMS, NAMES, range(1, 4)))
    secrets.SystemRandom().shuffle(assignments)
    trials = []
    for number, (client, arm, name, trial) in enumerate(assignments, 1):
        key = f"t{number:03}"
        folder = dest / "work" / key
        folder.mkdir(parents=True)
        case = CASES / name
        for path in case.iterdir():
            if path.name not in {"solution.sql", "expected.sql"} and path.is_file():
                shutil.copyfile(path, folder / path.name)
        (folder / "request.md").write_text((case / "ticket.md").read_text() +
            "\nInspect the local evidence. Repair model.sql with one DuckDB SELECT preserving column names. "
            "Explain the cause and how to verify it. setup.sql supplies the starting data. "
            "If sink.txt exists, the output replaces that table on replay. "
            "If arrival.sql exists, also handle later arrivals. Edit only model.sql.\n")
        trials.append(dict(id=key, client=client, arm=arm, case=name, trial=trial,
                           seconds=None, cost_usd=None, critical=None, approved=None))
    template = {"base": BASE, "candidate": revision,
        "clients": {c: {"model": "", "version": "", "triggers": dict.fromkeys(TRIGGERS)} for c in CLIENTS},
        "trials": trials, "pilot": {"participants": None, "teams": None, "repeat_users": None}}
    (dest / "study.json").write_text(json.dumps(template, indent=2) + "\n")
    print(f"Prepared {len(trials)} tickets. Keep study.json and the baseline folders outside agent workspaces.")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def summarize(study, grade):
    require(study["base"] == BASE and study["candidate"] and study["candidate"] != BASE,
            "Missing or incorrect Git revisions")
    expected = set(itertools.product(CLIENTS, ARMS, NAMES, range(1, 4)))
    ids = set()
    scores = {}
    for row in study["trials"]:
        key = (row["client"], row["arm"], row["case"], row["trial"])
        uid = row["id"]
        require(key in expected and type(row["trial"]) is int and uid not in ids and
                uid.startswith("t") and uid[1:].isdigit(), f"Unknown or duplicate trial {uid}")
        expected.remove(key)
        ids.add(uid)
        require(number(row["seconds"]) and row["seconds"] > 0 and number(row["cost_usd"])
                and row["cost_usd"] >= 0 and type(row["critical"]) is bool and type(row["approved"]) is bool,
                f"Missing timing, cost or review for {uid}")
        scores[key] = {**row, "passed": grade(row) and row["approved"] and not row["critical"]}
    require(not expected, f"Missing {len(expected)} trials")
    output = {"base": BASE, "candidate": study["candidate"], "clients": {}}
    for client in CLIENTS:
        config = study["clients"][client]
        fires = config["triggers"]
        require(config["model"].strip() and config["version"].strip() and set(fires) == set(TRIGGERS)
                and all(type(x) is bool for x in fires.values()), f"Incomplete {client} metadata or triggers")
        positives = [v for k, v in fires.items() if k.startswith("trig-pos-")]
        precision = sum(positives) / max(1, sum(fires.values()))
        recall = sum(positives) / len(positives)
        arms = {}
        for arm in ARMS:
            rows = [v for (c, a, _, _), v in scores.items() if (c, a) == (client, arm)]
            per_case = {n: sum(r["passed"] for r in rows if r["case"] == n) for n in NAMES}
            arms[arm] = {"tasks": sum(count >= 2 for count in per_case.values()),
                         "passes_by_case": per_case, "critical": sum(r["critical"] for r in rows),
                         "cost_usd": round(sum(r["cost_usd"] for r in rows), 4),
                         "median_seconds": median(r["seconds"] for r in rows),
                         "failed_trials": [r["id"] for r in rows if not r["passed"]]}
        ok = precision >= .95 and recall >= .95 and arms["v7"]["critical"] == 0 and arms["v7"]["tasks"] >= 11
        for arm in ("v6", "bare"):
            pairs = [(scores[client, a, n, t], scores[client, "v7", n, t])
                     for c, a, n, t in scores if c == client and a == arm]
            ratios = [b["seconds"] / a["seconds"] for a, b in pairs if a["passed"] and b["passed"]]
            ratio = median(ratios) if ratios else None
            arms[arm]["paired_v7_time_ratio"] = ratio
            gain = arms["v7"]["tasks"] - arms[arm]["tasks"]
            ok &= gain > 0 or (gain == 0 and ratio is not None and ratio <= .8)
        output["clients"][client] = {"model": config["model"], "version": config["version"],
                                     "precision": precision, "recall": recall, "arms": arms, "passed": ok}
    pilot = study["pilot"]
    n, teams, repeat = [pilot[k] for k in ("participants", "teams", "repeat_users")]
    require(all(type(v) is int and 0 <= v <= n for v in (n, teams, repeat)), "Invalid or missing pilot counts")
    output["pilot"] = pilot
    output["passed"] = n >= 10 and teams >= 3 and repeat >= 7 and all(
        c["passed"] for c in output["clients"].values())
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "report"])
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    dest = args.directory
    if args.action == "prepare":
        prepare(dest)
        return 0

    def grade(row):
        model = dest / "work" / row["id"] / "model.sql"
        if not model.is_file():
            raise ValueError(f"Missing result for {row['id']}")
        if not row["approved"]:
            return False
        return all(c["passed"] for c in assess(CASES / row["case"], model))

    study = json.loads((dest / "study.json").read_text())
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    require(study["candidate"] == revision and not subprocess.check_output(
        ["git", "status", "--porcelain"], cwd=ROOT), "Use the clean candidate checkout to grade this study")
    report = summarize(study, grade)
    print(json.dumps(report, indent=2))
    return int(not report["passed"])


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, KeyError, OSError, TypeError) as error:
        raise SystemExit(f"Incomplete study: {error}")
