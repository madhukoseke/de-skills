"""Tests for skills/data-engineering/scripts/spark_eventlog_summary.py."""

from __future__ import annotations

import gzip
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

from fixtures.spark_eventlog import build_events, write_jsonl, write_rolling  # noqa: E402

SCRIPT = ROOT / "skills" / "data-engineering" / "scripts" / "spark_eventlog_summary.py"
spec = importlib.util.spec_from_file_location("spark_eventlog_summary", SCRIPT)
assert spec is not None and spec.loader is not None
summary_mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = summary_mod  # dataclasses resolve annotations through sys.modules
spec.loader.exec_module(summary_mod)

TOTAL_TASKS = 400 + 40 + 400 + 200  # stages 1-4 in the synthetic application


def run(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = summary_mod.main(argv)
    return code, out.getvalue(), err.getvalue()


def zstd_available() -> bool:
    try:
        import zstandard  # noqa: F401
        return True
    except ImportError:
        return shutil.which("zstd") is not None


def zstd_compress(data: bytes) -> bytes:
    try:
        import zstandard
        return zstandard.ZstdCompressor().compress(data)
    except ImportError:
        return subprocess.run(["zstd", "-q", "-c"], input=data, stdout=subprocess.PIPE, check=True).stdout


class SparkEventLogSummaryTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.events = build_events()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def json_report(self, path: Path) -> dict:
        code, out, err = run([str(path), "--format", "json"])
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def stage(self, report: dict, stage_id: int) -> dict:
        return next(s for s in report["top_stages"] if s["stage_id"] == stage_id)

    def test_flags_data_skew_on_hot_partition_stage(self) -> None:
        report = self.json_report(write_jsonl(self.events, self.tmp / "app.json"))
        join = self.stage(report, 3)
        self.assertEqual(report["top_stages"][0]["stage_id"], 3, "the skewed join should dominate stage time")
        self.assertTrue(any(f.startswith("DATA-SKEW") for f in join["flags"]), join["flags"])
        self.assertGreater(join["duration_skew_ratio"], 100)
        self.assertGreater(join["data_skew_ratio"], 100)
        self.assertEqual(join["task_ms_max"], 51 * 60_000)
        self.assertGreater(join["disk_spill_bytes"], 30 * 1024 ** 3)

    def test_balanced_stages_are_not_flagged_as_skewed(self) -> None:
        report = self.json_report(write_jsonl(self.events, self.tmp / "app.json"))
        for stage_id in (1, 2):
            flags = self.stage(report, stage_id)["flags"]
            self.assertFalse(any("SKEW" in f or "STRAGGLER" in f for f in flags), flags)

    def test_reports_executor_loss_and_task_failures(self) -> None:
        report = self.json_report(write_jsonl(self.events, self.tmp / "app.json"))
        self.assertEqual(report["application"]["executors_removed"], 1)
        self.assertIn("exceeding physical memory limits", report["executor_removals"][0]["example"])
        self.assertEqual(report["application"]["failed_tasks"], 2)
        self.assertTrue(report["task_failures"][0]["reason"].startswith("ExecutorLostFailure"))
        groupby = self.stage(report, 4)
        self.assertIn("FAILED-TASKS: 2", groupby["flags"])
        self.assertTrue(any(f.startswith("SPILL") for f in groupby["flags"]))

    def test_extracts_configuration_and_app_metadata(self) -> None:
        report = self.json_report(write_jsonl(self.events, self.tmp / "app.json"))
        self.assertEqual(report["config"]["spark.sql.adaptive.enabled"], "true")
        self.assertEqual(report["config"]["spark.executor.memory"], "16g")
        self.assertEqual(report["application"]["spark_version"], "4.2.0")
        self.assertEqual(report["application"]["name"], "orders_nightly")

    def test_markdown_output_names_the_skewed_stage(self) -> None:
        code, out, _ = run([str(write_jsonl(self.events, self.tmp / "app.json")), "--top", "3"])
        self.assertEqual(code, 0)
        self.assertIn("## Slowest stages", out)
        self.assertIn("**Stage 3.0** — DATA-SKEW", out)
        self.assertIn("Container killed by YARN", out)

    def test_tolerates_malformed_lines(self) -> None:
        path = write_jsonl(self.events, self.tmp / "app.json", malformed_line=True)
        report = self.json_report(path)
        self.assertEqual(report["parse"]["malformed_lines"], 1)

    def test_reads_gzip(self) -> None:
        plain = write_jsonl(self.events, self.tmp / "app.json")
        gz_path = self.tmp / "app.json.gz"
        with plain.open("rb") as src, gzip.open(gz_path, "wb") as dst:
            shutil.copyfileobj(src, dst)
        self.assertEqual(self.json_report(gz_path)["application"]["tasks"], TOTAL_TASKS)

    @unittest.skipUnless(zstd_available(), "needs the zstandard package or the zstd CLI")
    def test_reads_zstd(self) -> None:
        plain = write_jsonl(self.events, self.tmp / "app.json")
        zst_path = self.tmp / "application_1.zstd"
        zst_path.write_bytes(zstd_compress(plain.read_bytes()))
        self.assertEqual(self.json_report(zst_path)["application"]["tasks"], TOTAL_TASKS)

    def test_json_that_is_not_an_event_counts_as_malformed(self) -> None:
        path = write_jsonl(self.events, self.tmp / "app.json")
        with path.open("a", encoding="utf-8") as fh:
            fh.write('[1, 2]\nnull\n"text"\n7\n')
        report = self.json_report(path)
        self.assertEqual(report["parse"]["malformed_lines"], 4)
        self.assertEqual(report["application"]["tasks"], TOTAL_TASKS)

    def damaged_reports(self, data: bytes, name: str) -> list[dict]:
        """Reports for a log cut short and for one with overwritten bytes, near its end."""
        cut, corrupt = self.tmp / f"cut-{name}", self.tmp / f"corrupt-{name}"
        cut.write_bytes(data[: len(data) * 3 // 4])
        middle = len(data) * 3 // 4
        corrupt.write_bytes(data[:middle] + b"\xff" * 64 + data[middle + 64 :])
        return [self.json_report(cut), self.json_report(corrupt)]

    def test_damaged_gzip_keeps_what_it_read_and_warns(self) -> None:
        plain = write_jsonl(self.events, self.tmp / "app.json").read_bytes()
        for report in self.damaged_reports(gzip.compress(plain), "app.json.gz"):
            self.assertGreater(report["parse"]["events"], 0)
            self.assertIn("stopped reading", " ".join(report["parse"]["warnings"]))

    @unittest.skipUnless(zstd_available(), "needs the zstandard package or the zstd CLI")
    def test_damaged_zstd_keeps_what_it_read_and_warns(self) -> None:
        # Several frames, as Spark writes when it flushes; every decoder must read past the first.
        plain = write_jsonl(self.events, self.tmp / "app.json").read_bytes()
        lines = plain.splitlines(keepends=True)
        data = b"".join(zstd_compress(b"".join(lines[i : i + 100])) for i in range(0, len(lines), 100))
        for name, hidden in self.zstd_decoders().items():
            with self.subTest(decoder=name), mock.patch.dict(sys.modules, hidden):
                whole = self.tmp / "whole.zstd"
                whole.write_bytes(data)
                report = self.json_report(whole)
                self.assertEqual(report["application"]["tasks"], TOTAL_TASKS)
                self.assertEqual(report["parse"]["warnings"], [])
                for report in self.damaged_reports(data, "app.zstd"):
                    self.assertGreater(report["parse"]["events"], 0)
                    self.assertIn("stopped reading", " ".join(report["parse"]["warnings"]))

    def zstd_decoders(self) -> dict[str, dict]:
        """Each decoder this machine has, with the modules to hide so that the script picks it."""
        decoders: dict[str, dict] = {}
        if importlib.util.find_spec("compression"):
            decoders["standard library"] = {}
        if importlib.util.find_spec("zstandard"):
            decoders["zstandard package"] = {"compression": None}
        if shutil.which("zstd"):
            decoders["zstd program"] = {"compression": None, "zstandard": None}
        return decoders

    def test_reads_rolling_directory_in_numeric_order(self) -> None:
        app_id = "application_1791331200000_0042"
        rolling = write_rolling(self.events, self.tmp / f"eventlog_v2_{app_id}", app_id)
        files = summary_mod.resolve_event_files(rolling)
        self.assertEqual([f.name.split("_")[1] for f in files], ["1", "2", "10"])
        self.assertEqual(self.json_report(rolling)["application"]["tasks"], TOTAL_TASKS)
        # A parent directory holding exactly one rolling log resolves to it.
        self.assertEqual(self.json_report(self.tmp)["application"]["tasks"], TOTAL_TASKS)

    def test_unsupported_codec_explains_alternatives(self) -> None:
        path = self.tmp / "app.lz4"
        path.write_bytes(b"\x00\x01")
        code, _, err = run([str(path)])
        self.assertEqual(code, 2)
        self.assertIn("History Server REST API", err)

    def test_non_event_file_is_rejected(self) -> None:
        path = self.tmp / "notes.txt"
        path.write_text("hello\nworld\n")
        code, _, err = run([str(path)])
        self.assertEqual(code, 1)
        self.assertIn("no Spark events", err)

    def test_percentile_interpolates(self) -> None:
        self.assertEqual(summary_mod.percentile([1, 2, 3, 4], 0.5), 2.5)
        self.assertEqual(summary_mod.percentile([10], 0.95), 10)
        self.assertEqual(summary_mod.percentile([], 0.5), 0.0)


if __name__ == "__main__":
    unittest.main()
