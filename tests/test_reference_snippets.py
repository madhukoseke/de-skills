"""Check every SQL and Python example in the skill, and run the SQL patterns it calls correct.

Examples are read from the Markdown itself, so an edit that breaks one fails here.
"""

from __future__ import annotations

import ast
import itertools
import re
import textwrap
import unittest
from pathlib import Path

import duckdb
import sqlglot
from sqlglot import exp
from urllib3.util.retry import Retry

SKILL = Path(__file__).resolve().parents[1] / "skills" / "data-engineering"
SQL_REFERENCE = "references/tech/sql.md"
FENCE = re.compile(r"^[ \t]*```(\w*)\n(.*?)^[ \t]*```", re.S | re.M)
# Generic SQL is checked as DuckDB, which also runs it below. A new file with SQL needs an entry.
DIALECTS = {
    "sql.md": "duckdb",
    "bigquery.md": "bigquery",
    "databricks-sql.md": "databricks",
    "redshift.md": "redshift",
    "snowflake.md": "snowflake",
}


def examples(language: str) -> list[tuple[str, str]]:
    """Return (location, code) for each fenced example in one language."""
    found = []
    for path in sorted(SKILL.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        for match in FENCE.finditer(text):
            if match[1] == language:
                line = text.count("\n", 0, match.start()) + 1
                found.append((f"{path.relative_to(SKILL)}:{line}", textwrap.dedent(match[2])))
    return found


def pattern(marker: str) -> str:
    """Return the one SQL example in the SQL reference that contains the marker."""
    hits = [code for where, code in examples("sql") if where.startswith(SQL_REFERENCE) and marker in code]
    if len(hits) != 1:
        raise AssertionError(f"expected one example containing {marker!r}, found {len(hits)}")
    return hits[0]


class ExampleSyntaxTest(unittest.TestCase):
    def test_sql_examples_parse_in_their_dialect(self) -> None:
        found = examples("sql")
        self.assertTrue(found)
        for where, code in found:
            with self.subTest(example=where):
                name = where.split("/")[-1].split(":")[0]
                self.assertIn(name, DIALECTS, "add this file's dialect to DIALECTS")
                for statement in sqlglot.parse(code, dialect=DIALECTS[name]):
                    # sqlglot wraps syntax it does not understand in Command instead of failing.
                    self.assertNotIsInstance(statement, exp.Command)

    def test_python_examples_parse(self) -> None:
        found = examples("python")
        self.assertTrue(found)
        for where, code in found:
            with self.subTest(example=where):
                ast.parse(code)

    def test_retry_example_waits_as_its_comment_says(self) -> None:
        code = next(code for _, code in examples("python") if "backoff_factor" in code)
        call = next(node for node in ast.walk(ast.parse(code))
                    if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "Retry")
        retry = eval(compile(ast.Expression(call), "example", "eval"), {"Retry": Retry})  # noqa: S307
        retry.backoff_jitter = 0
        waits = []
        for _ in range(4):
            retry = retry.increment("GET", "/", error=OSError())
            waits.append(retry.get_backoff_time())
        comment = re.search(r"backoff_factor=.*# waits (.*?), …", code)
        assert comment is not None
        self.assertEqual(waits, [float(value) for value in re.findall(r"\d+", comment[1])])


class SqlPatternTest(unittest.TestCase):
    def setUp(self) -> None:
        self.db = duckdb.connect(":memory:")
        self.addCleanup(self.db.close)

    def rows(self, sql: str | duckdb.Statement) -> list[tuple]:
        return self.db.execute(sql).fetchall()

    def test_uniqueness_check_finds_only_repeated_keys(self) -> None:
        self.db.execute("create table dim_customer as select unnest([1, 2, 2, 3, 3, 3]) as customer_id")
        self.assertEqual(self.rows(pattern("FROM dim_customer\nGROUP BY")), [(3, 3), (2, 2)])

    def test_left_join_filter_belongs_in_the_join(self) -> None:
        self.db.execute("""
            create table orders as select * from (values (1, 10), (2, 20), (3, null)) v(order_id, promo_id);
            create table promotions as select * from (values (10, 'A', true), (20, 'B', false)) v(promo_id, code, active);
        """)
        wrong, right = duckdb.extract_statements(pattern("Drops orders"))
        self.assertEqual(sorted(self.rows(wrong)), [(1, "A")])
        self.assertEqual(sorted(self.rows(right)), [(1, "A"), (2, None), (3, None)])

    def test_not_exists_survives_a_null(self) -> None:
        self.db.execute("""
            create table orders as select unnest([1, 2]) as order_id;
            create table refunds as select unnest([1, null]) as order_id;
        """)
        wrong, right = duckdb.extract_statements(pattern("Correct anti-join"))
        self.assertEqual(self.rows(wrong), [])
        self.assertEqual(self.rows(right), [(2,)])

    def test_latest_row_per_key_breaks_ties(self) -> None:
        self.db.execute("""
            create table events as select * from (values
                ('a', 1, 1, 'old'), ('a', 2, 2, 'tie'), ('a', 2, 3, 'new'), ('b', 1, 1, 'only')
            ) v(event_id, updated_at, ingestion_seq, body)
        """)
        with_qualify = pattern("ties cannot pick a random row")
        wrapped = pattern("AS rn")
        self.assertEqual(sorted(row[3] for row in self.rows(with_qualify)), ["new", "only"])
        self.assertEqual(sorted(row[3] for row in self.rows(wrapped)), ["new", "only"])

    def test_as_of_join_picks_one_version_on_the_boundary(self) -> None:
        self.db.execute("""
            create table fact_orders as select * from (values
                (1, 7, 5.00, timestamp '2026-01-31 23:59:59'),
                (2, 7, 6.00, timestamp '2026-02-01 00:00:00'),
                (3, 8, 7.00, timestamp '2026-02-01 00:00:00')) v(order_id, customer_id, amount, order_ts);
            create table dim_customer as select * from (values
                (7, 'retail', timestamp '2026-01-01', timestamp '2026-02-01'),
                (7, 'wholesale', timestamp '2026-02-01', timestamp '9999-12-31')
            ) v(customer_id, segment, valid_from, valid_to);
        """)
        self.assertEqual([(row[0], row[2]) for row in sorted(self.rows(pattern("f.order_ts <  d.valid_to")))],
                         [(1, "retail"), (2, "wholesale"), (3, None)])

    def test_running_total_counts_tied_timestamps_one_at_a_time(self) -> None:
        self.db.execute("""
            create table txns as select * from (values (1, 1, 1, 10), (1, 1, 2, 5), (1, 2, 3, 1))
                v(account_id, txn_ts, txn_id, amount)
        """)
        frame = pattern("ROWS BETWEEN UNBOUNDED PRECEDING")
        self.assertEqual(self.rows(f"select txn_id, {frame} from txns order by txn_id"), [(1, 10), (2, 15), (3, 16)])

    def test_sessions_split_only_after_more_than_thirty_minutes(self) -> None:
        self.db.execute("""
            create table events as select user_id, timestamp '2026-01-01' + to_minutes(m) as event_ts
            from (values (1, 0), (1, 30), (1, 61), (2, 0)) v(user_id, m)
        """)
        sessions = sorted((row[0], row[1].hour * 60 + row[1].minute, row[2])
                          for row in self.rows(pattern("new_session")))
        self.assertEqual(sessions, [(1, 0, 1), (1, 30, 1), (1, 61, 2), (2, 0, 1)])

    def test_type_two_maintenance_is_idempotent(self) -> None:
        self.db.execute("""
            create table dim_customer(customer_id int, segment varchar, region varchar,
                                      valid_from timestamp, valid_to timestamp, is_current boolean);
            insert into dim_customer values
                (1, 'retail', 'EU', '2026-01-01', '9999-12-31', true),
                (2, 'retail', null, '2026-01-01', '9999-12-31', true);
            create table stg_customer as select * from (values
                (1, 'wholesale', 'EU', timestamp '2026-02-01'),
                (2, 'retail', null, timestamp '2026-02-01'),
                (3, 'retail', 'US', timestamp '2026-02-01')) v(customer_id, segment, region, change_ts);
        """)
        summary = "select customer_id, segment, valid_to < '9999-01-01', is_current from dim_customer order by all"
        for _ in range(2):  # the second run repeats the same batch
            self.db.execute(pattern("Close current rows"))
            self.assertEqual(self.rows(summary), [(1, "retail", True, False), (1, "wholesale", False, True),
                                                  (2, "retail", False, True), (3, "retail", False, True)])

    def test_recursive_hierarchy_stops_on_a_cycle(self) -> None:
        self.db.execute("""
            create table org_units as select * from (values (1, null), (2, 1), (3, 2)) v(id, parent_id);
            insert into org_units values (2, 3);
        """)
        self.assertEqual(max(row[2] for row in self.rows(pattern("WITH RECURSIVE tree"))), 50)


class MergePatternTest(unittest.TestCase):
    """The upsert must end in the same state whatever order the changes arrive in."""

    CHANGES = [(1, "open", 1, "I"), (1, None, 2, "D"), (1, "reopened", 3, "I"),
               (2, "open", 1, "I"), (2, "paid", 2, "U"), (2, None, 3, "D"),
               (3, "open", 1, "I"), (3, "paid", 2, "U")]
    FINAL = [(1, "reopened", 3, False), (2, None, 3, True), (3, "paid", 2, False)]

    def setUp(self) -> None:
        self.db = duckdb.connect(":memory:")
        self.addCleanup(self.db.close)
        self.merge = pattern("MERGE INTO analytics.orders").replace(":last_watermark", "TIMESTAMP '2026-01-03'")

    def apply(self, batches: list[list[tuple]]) -> list[tuple]:
        self.db.execute("""
            create schema if not exists analytics; create schema if not exists staging;
            create or replace table analytics.orders(
                order_id int, status varchar, amount int, change_seq int, is_deleted boolean);
            create or replace table staging.order_changes(
                order_id int, status varchar, amount int, change_seq int, _op varchar, _loaded_at timestamp);
        """)
        for batch in batches:
            self.db.execute("delete from staging.order_changes")
            for order_id, status, seq, op in batch:
                self.db.execute("insert into staging.order_changes values (?, ?, ?, ?, ?, '2026-01-02')",
                                [order_id, status, seq * 10, seq, op])
            self.db.execute(self.merge)
        return self.db.execute(
            "select order_id, status, change_seq, is_deleted from analytics.orders order by all").fetchall()

    def test_one_batch_and_its_replay(self) -> None:
        self.assertEqual(self.apply([self.CHANGES]), self.FINAL)
        self.assertEqual(self.apply([self.CHANGES, self.CHANGES]), self.FINAL)

    def test_a_late_older_delete_keeps_the_newer_row(self) -> None:
        self.assertEqual(self.apply([[(1, "reopened", 3, "I")], [(1, None, 2, "D")]]), [(1, "reopened", 3, False)])

    def test_a_late_older_update_does_not_revive_a_deleted_row(self) -> None:
        self.assertEqual(self.apply([[(2, "open", 1, "I")], [(2, None, 3, "D")], [(2, "paid", 2, "U")]]),
                         [(2, None, 3, True)])

    def test_every_arrival_order_ends_in_the_same_state(self) -> None:
        by_key = [[change for change in self.CHANGES if change[0] == key] for key in (1, 2, 3)]
        expected = {row[0]: row for row in self.FINAL}
        for changes in by_key:
            for order in itertools.permutations(changes):
                with self.subTest(order=[change[2] for change in order]):
                    self.assertEqual(self.apply([[change] for change in order]), [expected[order[0][0]]])


if __name__ == "__main__":
    unittest.main()
