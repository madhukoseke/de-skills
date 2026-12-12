"""Tests for scan_antipatterns.py, inspect_project.py, and estimate_capacity.py.

Fixture secrets are assembled at runtime, so this file holds no credential-shaped literal.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "data-engineering" / "scripts"

FAKE_AWS_KEY = "AKIA" + "Z" * 16
FAKE_PASSWORD_TEXT = "hunter" + "2" * 4
FAKE_URL_PASSWORD_TEXT = "s3cret" + "pw"
FAKE_ENV_SECRET_TEXT = "supersecret" + "value"
FAKE_GITHUB_TOKEN = "ghp_" + "a" * 36

DAG = """\
from airflow import DAG
from airflow.models import Variable
from airflow.providers.amazon.aws.sensors.s3 import S3KeySensor
from datetime import datetime
import requests

CONFIG = Variable.get("cfg")

with DAG("orders", start_date=datetime(2020, 1, 1), catchup=True) as dag:
    wait = S3KeySensor(task_id="wait", bucket_key="s3://landing/orders/")
    ready = S3KeySensor(task_id="ready", bucket_key="s3://landing/x", mode="reschedule", timeout=3600)

    def load():
        token = Variable.get("api_token")
        run_date = datetime.now()
        r = requests.get("https://api.example.com/orders")
        ok = requests.get(
            "https://api.example.com/status",
            timeout=(5, 30),
        )
        try:
            r.raise_for_status()
        except Exception:
            pass
        try:
            import orjson
        except ImportError:
            pass
"""

JOB = '''\
"""Nightly orders job. Avoid df.collect() on big data."""
from pyspark.sql import SparkSession, functions as F
from pyspark.sql.functions import udf

spark = SparkSession.builder.getOrCreate()
df = spark.read.table("raw.orders")
rows = df.collect()
latest = df.agg(F.max("updated_at")).collect()[0][0]
deduped = df.dropDuplicates(["order_id"])
df.repartition(1).write.mode("overwrite").partitionBy("order_date").parquet("s3://lake/orders")
df.write.mode("overwrite").option("partitionOverwriteMode", "dynamic").partitionBy("order_date").parquet("s3://lake/v2")
(df.write
   .mode("overwrite")
   .partitionBy("order_date")
   .parquet("s3://lake/v3"))
df.write.mode("overwrite").saveAsTable("analytics.small_dimension")
df.write.mode("append").saveAsTable("analytics.orders_log")


@udf("string")
def normalize(value):
    return value.strip()
'''

ORDERS_SQL = """\
-- SELECT * FROM raw.everything is how this used to work
with source as (
    select * from raw.orders
),
final as (
    select order_id, amount from source
    where customer_id not in (select customer_id from blocked)
)
select * from final
"""

PAYMENTS_SQL = """\
create table payments (payment_id int, amount float, fee_amount decimal(18, 2));
select payment_id, row_number() over (partition by payment_id) as rn from payments;
select payment_id, row_number() over (partition by coalesce(payment_id, 0) order by updated_at desc) as rn from payments;
"""

SETTINGS = "\n".join([
    "import os",
    "from datetime import datetime",
    "",
    'AWS_KEY = "' + FAKE_AWS_KEY + '"',
    'password = "' + FAKE_PASSWORD_TEXT + '"',
    'DB_URL = "postgresql://etl:' + FAKE_URL_PASSWORD_TEXT + '@db.internal/orders"',
    'DB_PASSWORD = os.environ["DB_PASSWORD"]',
    'EXAMPLE_KEY = "AKIAIOSFODNN7EXAMPLE"',
    'api_key = "test-key-not-real"',
    "STAMP = datetime.utcnow()",
    "",
])

ENV = "DB_PASSWORD=" + FAKE_ENV_SECRET_TEXT + "\nAPI_TOKEN=${FROM_VAULT}\n"

TEST_JOB = ("from pyspark.sql import SparkSession\n"
            'GITHUB_TOKEN = "' + FAKE_GITHUB_TOKEN + '"\n'
            "rows = SparkSession.builder.getOrCreate().range(3).collect()\n")


def run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPTS / script), *args], capture_output=True, text=True, timeout=60)


def scan_json(repo: Path, *args: str) -> dict:
    return json.loads(run("scan_antipatterns.py", str(repo), "--format", "json", *args).stdout)


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def line_of(text: str, needle: str) -> int:
    return next(number for number, line in enumerate(text.splitlines(), start=1) if needle in line)


class ScanAntipatternsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.repo = Path(tempfile.mkdtemp())
        write(cls.repo, "dags/orders.py", DAG)
        write(cls.repo, "jobs/orders_job.py", JOB)
        write(cls.repo, "models/orders.sql", ORDERS_SQL)
        write(cls.repo, "models/payments.sql", PAYMENTS_SQL)
        write(cls.repo, "config/settings.py", SETTINGS)
        write(cls.repo, ".env", ENV)
        write(cls.repo, ".env.example", "DB_PASSWORD=changeme-not-real\n")
        write(cls.repo, "tests/test_jobs.py", TEST_JOB)
        write(cls.repo, ".gitignore", "local/\n")
        write(cls.repo, "local/creds.py", 'password = "' + FAKE_PASSWORD_TEXT + '"\n')
        cls.result = scan_json(cls.repo)
        cls.findings = cls.result["findings"]

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.repo, ignore_errors=True)

    def lines(self, rule_id: str, path: str) -> list[int]:
        return sorted(f["line"] for f in self.findings if f["id"] == rule_id and f["path"] == path)

    def test_dag_rules_flag_only_the_risky_calls(self) -> None:
        path = "dags/orders.py"
        self.assertEqual(self.lines("AP25", path), [line_of(DAG, "CONFIG = Variable.get")])
        self.assertEqual(self.lines("AP26", path), [line_of(DAG, "wait = S3KeySensor")])
        self.assertEqual(self.lines("AP24", path), [line_of(DAG, "catchup=True")])
        self.assertEqual(self.lines("AP18", path), [line_of(DAG, "datetime.now()")])
        self.assertEqual(self.lines("AP31", path), [line_of(DAG, 'requests.get("https://api.example.com/orders")')])
        self.assertEqual(self.lines("AP15", path), [line_of(DAG, "except Exception:")])

    def test_spark_rules_ignore_docstrings_bounded_results_and_dynamic_overwrites(self) -> None:
        path = "jobs/orders_job.py"
        self.assertEqual(self.lines("AP02", path), [line_of(JOB, "rows = df.collect()")])
        self.assertEqual(self.lines("AP19", path), [line_of(JOB, "dropDuplicates")])
        self.assertEqual(self.lines("AP04", path), [line_of(JOB, "repartition(1)")])
        self.assertEqual(self.lines("AP32", path), [line_of(JOB, "repartition(1)"), line_of(JOB, '   .mode("overwrite")')])
        self.assertEqual(self.lines("AP17", path), [line_of(JOB, "orders_log")])
        self.assertEqual(self.lines("AP03", path), [line_of(JOB, "@udf")])

    def test_sql_rules_skip_comments_and_cte_references(self) -> None:
        self.assertEqual(self.lines("AP01", "models/orders.sql"), [line_of(ORDERS_SQL, "raw.orders")])
        self.assertEqual(self.lines("AP20", "models/orders.sql"), [line_of(ORDERS_SQL, "not in")])
        self.assertEqual(self.lines("AP22", "models/payments.sql"), [1])
        self.assertEqual(self.lines("AP19", "models/payments.sql"), [2])

    def test_credentials_are_found_and_redacted(self) -> None:
        self.assertEqual(self.lines("AP07", "config/settings.py"),
                         [line_of(SETTINGS, "AWS_KEY"), line_of(SETTINGS, "password ="), line_of(SETTINGS, "DB_URL")])
        self.assertEqual(self.lines("AP07", ".env"), [1])
        self.assertEqual(self.lines("AP07", "tests/test_jobs.py"), [2])
        self.assertEqual(self.lines("AP23", "config/settings.py"), [line_of(SETTINGS, "utcnow")])
        self.assertEqual(self.lines("AP18", "config/settings.py"), [])
        dumped = json.dumps(self.findings)
        for secret in (FAKE_AWS_KEY, FAKE_PASSWORD_TEXT, FAKE_URL_PASSWORD_TEXT, FAKE_ENV_SECRET_TEXT, FAKE_GITHUB_TOKEN):
            self.assertNotIn(secret, dumped)

    def test_gitignored_and_example_files_are_skipped(self) -> None:
        paths = {f["path"] for f in self.findings}
        self.assertNotIn("local/creds.py", paths)
        self.assertNotIn(".env.example", paths)

    def test_test_files_get_credential_rules_unless_included(self) -> None:
        self.assertEqual({f["id"] for f in self.findings if f["path"].startswith("tests/")}, {"AP07"})
        self.assertEqual(self.result["test_files_credentials_only"], 1)
        everything = scan_json(self.repo, "--include-tests")
        self.assertIn("AP02", {f["id"] for f in everything["findings"] if f["path"].startswith("tests/")})

    def test_fail_on_exit_code_and_markdown(self) -> None:
        result = run("scan_antipatterns.py", str(self.repo), "--fail-on", "P0")
        self.assertEqual(result.returncode, 1)
        self.assertIn("| P0 | AP07 |", result.stdout)
        self.assertIn("credentials only", result.stdout)

    def test_min_severity_filters(self) -> None:
        findings = scan_json(self.repo, "--min-severity", "P1")["findings"]
        self.assertTrue(findings)
        self.assertTrue(all(f["severity"] in ("P0", "P1") for f in findings))

    def test_max_per_rule_caps_listed_rows_but_keeps_counts(self) -> None:
        repo = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, repo, True)
        write(repo, "job.py", "from pyspark.sql import SparkSession\n" + "rows = df.collect()\n" * 3)
        result = scan_json(repo, "--max-per-rule", "1")
        self.assertEqual(len(result["findings"]), 1)
        self.assertEqual((result["total"], result["omitted"]), (3, 2))
        self.assertEqual([(s["id"], s["count"]) for s in result["summary"]], [("AP02", 3)])

    def test_clean_repo_has_no_candidates(self) -> None:
        clean = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, clean, True)
        write(clean, "transform.py", "def add(a, b):\n    return a + b\n")
        self.assertEqual(scan_json(clean)["findings"], [])

    def test_unparseable_python_is_still_scanned(self) -> None:
        broken = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, broken, True)
        write(broken, "job.py", 'from pyspark.sql import SparkSession\nrows = df.collect()\nx = """unterminated\n')
        self.assertEqual([f["id"] for f in scan_json(broken)["findings"]], ["AP02"])


class InspectProjectTest(unittest.TestCase):
    def test_detects_stack_shape_and_skips_prose_and_ignored_paths(self) -> None:
        repo = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, repo, True)
        write(repo, "dbt_project.yml", "name: shop\n")
        write(repo, "profiles.yml", "shop:\n  outputs:\n    prod:\n      type: snowflake\n")
        write(repo, "requirements.txt", "apache-airflow==3.1.0\ndbt-snowflake\n")
        write(repo, "jobs/j.py", '"""Kafka is only mentioned here."""\n# kafka later\nfrom pyspark.sql import SparkSession\n')
        write(repo, "models/staging/stg_orders.sql", "select 1 as id\n")
        write(repo, "models/staging/schema.yml", "version: 2\n")
        write(repo, ".github/workflows/ci.yml", "on: push\n")
        write(repo, "tests/test_j.py", "def test_x():\n    pass\n")
        write(repo, "tests/fixtures/rows.json", "[]\n")
        write(repo, "docs/runbooks/orders.md", "# Orders runbook\n")
        write(repo, ".gitignore", "output/\n")
        write(repo, "output/run.py", "import duckdb\n")
        result = json.loads(run("inspect_project.py", str(repo)).stdout)
        for tech in ("dbt", "airflow", "spark", "snowflake"):
            self.assertIn(tech, result["technologies"])
        self.assertNotIn("kafka", result["technologies"])
        self.assertNotIn("duckdb", result["technologies"])
        self.assertEqual(result["ci"], [".github/workflows/ci.yml"])
        self.assertEqual(result["tests"]["files"], 1)
        self.assertEqual(result["docs"]["runbooks"], ["docs/runbooks/orders.md"])
        self.assertEqual(result["dbt"]["models"], 1)
        self.assertEqual(result["dbt"]["model_yaml_files"], 1)
        self.assertIn("| dbt |", run("inspect_project.py", str(repo), "--format", "markdown").stdout)


class EstimateCapacityTest(unittest.TestCase):
    ARGS = ["--records-per-day", "86400000", "--avg-record-bytes", "500", "--stream-partitions", "6",
            "--partition-write-mibps", "1", "--processing-mibps", "40", "--batch-window-hours", "2",
            "--backfill-days", "30", "--backfill-hours", "12", "--format", "json"]

    def test_repeatable_and_finds_first_break(self) -> None:
        first = json.loads(run("estimate_capacity.py", *self.ARGS).stdout)
        second = json.loads(run("estimate_capacity.py", *self.ARGS).stdout)
        self.assertEqual(first, second)
        one_x = first["scales"][0]
        # 1,000 records/s average × 3 peak × 1.4 headroom × 500 B ≈ 2.0 MiB/s over 6 partitions: fits 1 MiB/s each.
        self.assertEqual(one_x["peakRecordsPerSecondWithHeadroom"], 4200.0)
        self.assertFalse(one_x["breaks"])
        ten_x = first["scales"][1]
        self.assertTrue(any("stream partitions" in b for b in ten_x["breaks"]))
        self.assertEqual(first["firstBreakingFactor"], 10.0)
        self.assertGreater(first["backfill"]["requiredLogicalMiBPerSecond"], 0)

    def test_markdown_output(self) -> None:
        args = [a for a in self.ARGS if a not in ("--format", "json")]
        out = run("estimate_capacity.py", *args).stdout
        self.assertIn("| Scale |", out)
        self.assertIn("First factor with a breaking constraint", out)

    def test_partition_flags_require_both_options(self) -> None:
        result = run("estimate_capacity.py", "--records-per-day", "10", "--avg-record-bytes", "10",
                     "--stream-partitions", "2")
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
