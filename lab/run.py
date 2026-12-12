#!/usr/bin/env python3
"""Reproduce or grade a repair in the local Data Engineering Failure Lab."""
import argparse
from collections import Counter
from pathlib import Path

import duckdb

CASES = Path(__file__).resolve().parent / "cases"
NAMES = sorted(p.name for p in CASES.iterdir() if (p / "ticket.md").is_file())


def rows(db, sql):
    cursor = db.execute(sql)
    return [c[0] for c in cursor.description], Counter(cursor.fetchall())


def assess(case, model):
    """Compare exact values, multiplicity and column names, including on replay."""
    with duckdb.connect(":memory:", config={"enable_external_access": False, "threads": 1,
                                            "memory_limit": "256MB"}) as db:
        db.execute("SET TimeZone='UTC'")
        db.execute((case / "setup.sql").read_text())
        expected = (case / "expected.sql").read_text()
        arrival, sink = case / "arrival.sql", case / "sink.txt"
        sql = model.read_text()
        statements = db.extract_statements(sql)
        if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
            raise ValueError("The model must contain one SELECT statement.")
        stages = ["initial", "replay"]
        if arrival.exists():
            stages += ["late input", "late replay"]
        checks = []
        for stage in stages:
            if stage == "late input":
                db.execute(arrival.read_text())
            columns, wanted = rows(db, expected)
            actual_columns, got = rows(db, sql)
            passed = columns == actual_columns and wanted == got
            checks.append({"stage": stage, "passed": passed, "expected": wanted.total(),
                           "actual": got.total(), "missing": (wanted - got).total(),
                           "unexpected": (got - wanted).total(),
                           "columns": columns == actual_columns})
            if not passed:
                break
            if sink.exists():
                # Reuse the output as the next run's input instead of resetting state.
                table = sink.read_text().strip()
                if not table.isidentifier():
                    raise ValueError("Invalid sink")
                db.execute(f"delete from {table}")
                if got:
                    placeholders = ", ".join("?" for _ in columns)
                    db.executemany(f"insert into {table} values ({placeholders})", list(got.elements()))
        return checks


def verify(case, model, expect_pass):
    checks = assess(case, model)
    passed = all(c["passed"] for c in checks)
    evidence = ", ".join(
        "{stage} {actual}/{expected} rows ({missing} missing, {unexpected} unexpected)".format(**c)
        + ("" if c["columns"] else " column mismatch") for c in checks)
    print(f"{case.name} / {model.name}   {'PASS' if passed else 'FAIL'}   {evidence}")
    return passed == expect_pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=NAMES + ["all"], default="missing-orders", nargs="?")
    parser.add_argument("--check", type=Path, help="Grade one local replacement SELECT against the fixture")
    args = parser.parse_args()
    if args.check:
        if args.case == "all":
            parser.error("Choose one case for --check")
        return int(not verify(CASES / args.case, args.check, True))
    ok = True
    for name in NAMES if args.case == "all" else [args.case]:
        case = CASES / name
        print("\n" + (case / "ticket.md").read_text().strip())
        ok &= verify(case, case / "model.sql", False)
        ok &= verify(case, case / "solution.sql", True)
    print("\n" + ("Reproduced each defect and verified each repair." if ok else "Unexpected outcome."))
    return int(not ok)


if __name__ == "__main__":
    raise SystemExit(main())
