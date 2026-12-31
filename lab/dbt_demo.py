#!/usr/bin/env python3
"""Run the missing-orders incident in an isolated local dbt project."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

import duckdb

LAB = Path(__file__).resolve().parent
CASE = LAB / "cases/missing-orders"
ANALYZER = LAB.parent / "skills/data-engineering/scripts/dbt_evidence.py"
LIMIT_MINUTES = 10


def dbt_build(project, step):
    """Run dbt, showing progress: its first start on a machine can take a minute or more."""
    dbt = shutil.which("dbt", path=str(Path(sys.executable).parent)) or shutil.which("dbt")
    if not dbt:
        raise SystemExit("dbt is not installed. Run: python -m pip install -r lab/requirements.txt")
    env = {key: value for key, value in os.environ.items() if not key.startswith("DBT_")}
    env.update(DBT_SEND_ANONYMOUS_USAGE_STATS="false", DBT_USE_COLORS="false")
    print(f"{step} ... ", end="", flush=True)
    started = time.monotonic()
    try:
        result = subprocess.run([dbt, "build", "--profiles-dir", ".", "--target", "lab"], cwd=project, env=env,
                                capture_output=True, text=True, timeout=LIMIT_MINUTES * 60)
    except subprocess.TimeoutExpired:
        raise SystemExit(f"\ndbt did not finish in {LIMIT_MINUTES} minutes. Check that `{dbt} --version` "
                         "answers, then run this again.") from None
    print(f"{time.monotonic() - started:.0f}s", flush=True)
    return result


def build(project, step, *, broken=False):
    result = dbt_build(project, step)
    if result.returncode != int(broken):
        raise SystemExit(f"dbt build ended with exit code {result.returncode}, expected {int(broken)}.\n"
                         + result.stdout + result.stderr)
    target = project / "target"
    evidence = json.loads(subprocess.check_output([sys.executable, ANALYZER, target]))
    if broken:
        print(json.dumps(evidence, indent=2))
        failures = evidence["failures"]
        if len(failures) != 1 or failures[0]["id"] != "test.order_lab.reconcile_orders" or failures[0]["status"] != "fail":
            raise RuntimeError("Expected only the orders reconciliation test to fail.")
    elif evidence["failures"] or evidence["skipped"]:
        raise RuntimeError(evidence)
    with duckdb.connect(str(project / "lab.duckdb"), read_only=True) as db:
        rows = db.execute("select * from fct_orders order by order_id").fetchall()
        wanted = db.execute((CASE / "expected.sql").read_text() + " order by order_id").fetchall()
        if broken:
            if len(rows) != 970 or len(wanted) != 1000:
                raise RuntimeError("Unexpected initial discrepancy")
        elif rows != wanted:
            raise RuntimeError("Published rows differ from the source contract.")
        print(f"Published {len(rows)}/{len(wanted)} orders. {sum(r[2] is None for r in rows)} pending CRM.")
        return rows


def main():
    print("Four dbt builds. The first can take a minute or more while Python loads dbt.", flush=True)
    with tempfile.TemporaryDirectory(prefix="order-lab-") as directory:
        project = Path(directory) / "project"
        shutil.copytree(LAB / "dbt", project, ignore=shutil.ignore_patterns("target", "logs", "*.duckdb*"))
        database = str(project / "lab.duckdb")
        with duckdb.connect(database) as db:
            db.execute((CASE / "setup.sql").read_text())
        build(project, "1/4 original model, one test should fail", broken=True)
        shutil.copyfile(CASE / "solution.sql", project / "models/fct_orders.sql")
        fixed = build(project, "2/4 repaired model")
        if build(project, "3/4 same input again") != fixed:
            raise RuntimeError("Replay changed the result.")
        with duckdb.connect(database) as db:
            db.execute((CASE / "arrival.sql").read_text())
        build(project, "4/4 after the late CRM update")
        print("PASS — missing orders restored, replay stable, customer segments refreshed.")


if __name__ == "__main__":
    main()
