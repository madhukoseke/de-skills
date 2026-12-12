"""Tests for skills/data-engineering/scripts/dq_sql.py.

When sqlglot is installed (tests/requirements.txt), every generated statement is parsed with
the matching sqlglot dialect, so dialect mistakes fail the suite.
"""

from __future__ import annotations

import importlib.util
import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "data-engineering" / "scripts" / "dq_sql.py"
spec = importlib.util.spec_from_file_location("dq_sql", SCRIPT)
assert spec is not None and spec.loader is not None
dq = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = dq
spec.loader.exec_module(dq)

try:
    import sqlglot
except ImportError:  # pragma: no cover
    sqlglot = None

SQLGLOT_DIALECT = {"bigquery": "bigquery", "snowflake": "snowflake", "redshift": "redshift",
                   "postgres": "postgres", "databricks": "databricks", "spark": "spark", "trino": "trino",
                   "athena": "athena", "duckdb": "duckdb"}

CASES = {
    "profile": ["--table", "analytics.orders", "--columns", "order_id,amount,status"],
    "duplicates": ["--table", "analytics.orders", "--key", "order_id,line_no"],
    "freshness": ["--table", "analytics.orders", "--ts", "loaded_at"],
    "volume": ["--table", "analytics.orders", "--ts", "created_at", "--days", "28"],
    "reconcile": ["--source", "legacy.orders", "--target", "analytics.orders", "--key", "order_id",
                  "--columns", "status,amount", "--group-by", "order_date", "--sum-columns", "amount"],
}


def generate(command: str, dialect: str, extra: list[str]) -> str:
    out = io.StringIO()
    with redirect_stdout(out):
        dq.main([command, "--dialect", dialect, *extra])
    return out.getvalue()


class DqSqlTest(unittest.TestCase):
    def test_every_command_and_dialect_generates_sql(self) -> None:
        for command, extra in CASES.items():
            for dialect in dq.DIALECTS:
                with self.subTest(command=command, dialect=dialect):
                    sql = generate(command, dialect, extra)
                    self.assertIn("SELECT", sql)

    @unittest.skipIf(sqlglot is None, "sqlglot not installed")
    def test_generated_sql_parses_in_its_dialect(self) -> None:
        for command, extra in CASES.items():
            for dialect in dq.DIALECTS:
                with self.subTest(command=command, dialect=dialect):
                    sql = generate(command, dialect, extra)
                    statements = [s for s in sqlglot.parse(sql, read=SQLGLOT_DIALECT[dialect]) if s is not None]
                    self.assertTrue(statements)

    def test_dialect_specific_details(self) -> None:
        self.assertIn("TIMESTAMP_DIFF(CURRENT_TIMESTAMP()", generate("freshness", "bigquery", CASES["freshness"]))
        self.assertIn("DATEDIFF('minute'", generate("freshness", "snowflake", CASES["freshness"]))
        self.assertIn("GETDATE()", generate("freshness", "redshift", CASES["freshness"]))
        self.assertIn("date_diff('minute'", generate("freshness", "athena", CASES["freshness"]))
        self.assertIn("FULL OUTER JOIN", generate("reconcile", "redshift", CASES["reconcile"]))

    def test_reconcile_respects_scope_and_grain(self):
        from decimal import Decimal
        import duckdb
        with duckdb.connect(":memory:") as db:
            db.execute("""
                create table incoming(id int, day int, amount decimal(24,2), label varchar);
                insert into incoming values (1,1,9007199254740993.01,NULL), (2,1,0,'a|b'),
                    (3,1,0,'d'),(3,1,0,'d'), (NULL,1,0,'q'), (4,2,4,'ignore'), (6,3,0,'lost');
                create table published as select * from incoming where id < 4;
                update published set label = '<NULL>' where id=1;
                delete from published where id=3;
                insert into published values (3,1,0,'d'), (7,2,1,'ignore');
            """)
            sql = generate("reconcile","duckdb",["--source","incoming","--target","published",
                           "--where","day <> 2","--key","id","--columns","label",
                           "--group-by","day","--sum-columns","amount"])
            results = [db.execute(stmt).fetchall() for stmt in db.extract_statements(sql)]
            self.assertEqual(results[0], [(1,5,Decimal("9007199254740993.01"),3),(3,1,0,1)])
            self.assertEqual(results[1], [(1,3,Decimal("9007199254740993.01"),3)])
            self.assertCountEqual(results[2], [(3,2),(None,1)])
            self.assertFalse(results[3])
            self.assertCountEqual(results[4], [(1,1,"values_differ"),(6,None,"missing_in_target")])

    def test_cross_engine_reconcile_skips_join(self) -> None:
        sql = generate("reconcile", "redshift", CASES["reconcile"] + ["--target-dialect", "bigquery"])
        self.assertIn("not comparable across engines", sql)
        self.assertNotIn("FULL OUTER JOIN", sql)

    def test_volume_averages_use_floating_point(self) -> None:
        self.assertIn("CAST(row_count AS DOUBLE PRECISION)", generate("volume", "redshift", CASES["volume"]))


if __name__ == "__main__":
    unittest.main()
