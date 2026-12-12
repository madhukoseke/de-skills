#!/usr/bin/env python3
"""Exercise the skill's SQL generator against three local ADE-Bench fixtures."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import duckdb

SQL = Path(__file__).resolve().parents[1] / "skills/data-engineering/scripts/dq_sql.py"
DATABASE = "2d14bd7097fab0ac3f0ca8ff8d4d4e1ec869f9eda65b77b72cb60ccfdfcc32f9"
SEEDS = {
    "003": ("dim_customer", "4cc98c2d3827a6220cb96d7107f096026d74664e46b7d67ccb2ed9a6c57c4e7d"),
    "004": ("obt_product_inventory", "3a10a70f5c8424953a6f9ede51085bd30f63447d6f73ab528cf101ddbd236ed5"),
    "005": ("fact_inventory", "95f6bbd337aed8c88e0e4b5993a66b216ef0b508ccf72fca2a2f3ca52656f46d"),
}


def check(condition, label):
    if not condition:
        raise ValueError(f"Failed check for {label}")


def verify(path, digest):
    with path.open("rb") as f:
        check(hashlib.file_digest(f, "sha256").hexdigest() == digest, path.name)


def answers(root):
    results = {}
    for task, (model, digest) in SEEDS.items():
        path = root / "tasks" / f"analytics_engineering{task}" / "seeds" / f"solution__{model}.csv"
        verify(path, digest)
        with path.open(newline="") as f:
            results[task] = list(csv.DictReader(f))
    return results


def queries(db, *args):
    text = subprocess.check_output([sys.executable, str(SQL), *args, "--dialect", "duckdb"], text=True)
    return [db.execute(statement).fetchall() for statement in db.extract_statements(text)]


def grade(db, expected):
    db.execute("create temp view customers_raw as select id as customer_id from customer")
    db.execute("create temp view inventory as select id as inventory_id, product_id from inventory_transactions")
    # Reproduce the source duplication from task 005 without writing to the fixture.
    db.execute("""create temp view repeated as select * from inventory
                  union all select * from inventory where product_id % 2 = 0""")
    results = {}
    for task, view, key in [("003", "customers_raw", "customer_id"), ("005", "repeated", "inventory_id")]:
        duplicates, summary = queries(db, "duplicates", "--table", view, "--key", key)
        wanted = Counter(int(row[key]) for row in expected[task])
        observed = Counter(i for (i,) in db.execute(f"select {key} from {view}").fetchall())
        check(set(duplicates) == {(k, n) for k, n in observed.items() if n > 1}, task)
        check(summary == [(observed.total(), len(wanted), observed.total() - wanted.total())], task)
        check(Counter(observed.keys()) == wanted, task)
        results[task] = dict(rows=observed.total(), keys=len(wanted), surplus=summary[0][2])

    # Mirror stg_products' supplier filter. Probe the loss from an inner join.
    db.execute("""create temp view product_keys as
                  select distinct id from products where supplier_ids not like '%;%'""")
    wanted = Counter(int(r["inventory_id"]) for r in expected["004"])
    missing = {int(r["inventory_id"]) for r in expected["004"] if not r["product_id"]}
    for join in ("inner", "left"):
        target = f"inventory_{join}"
        db.execute(f"""create temp view {target} as select i.inventory_id from inventory i
                       {join} join product_keys p on i.product_id = p.id""")
        source, actual, bad_s, bad_t, delta = queries(
            db, "reconcile", "--source", "inventory", "--target", target, "--key", "inventory_id")
        absent = missing if join == "inner" else set()
        check(not bad_s and not bad_t and source == [("all", wanted.total(), len(wanted))], join)
        check(Counter(delta) == Counter((k, None, "missing_in_target") for k in absent), join)
        rows = db.execute(f"select inventory_id from {target}").fetchall()
        check(Counter(k for (k,) in rows) == wanted - Counter(absent), join)
        results[f"004_{join}"] = dict(rows=actual[0][1], missing=len(delta))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    verify(args.database, DATABASE)
    expected = answers(args.checkout)
    with duckdb.connect(str(args.database), read_only=True, config={"enable_external_access": False}) as db:
        print(json.dumps(grade(db, expected), indent=2))


if __name__ == "__main__":
    main()
