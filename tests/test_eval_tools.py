"""Tests for evals/tools/benchmark_report.py and evals/tools/trigger_report.py with synthetic results."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "evals" / "tools"


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, TOOLS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


benchmark = load("benchmark_report")
trigger = load("trigger_report")


def run(score=1.0, error=None, graders=None):
    return {"score": score, "error": error, "graders": graders or [{"name": "fix", "passed": True, "scored": True}]}


def result(*, partial=False, with_runs=None, without_runs=None):
    return {"partial": partial, "cases": [{"name": "c", "arms": {"with": with_runs or [run()],
                                                                 "without": without_runs or [run()]}}]}


class BenchmarkCompletenessTest(unittest.TestCase):
    def test_a_clean_result_is_complete(self) -> None:
        self.assertTrue(benchmark.complete(result()))

    def test_partial_limit_and_judge_failures_are_incomplete(self) -> None:
        self.assertFalse(benchmark.complete(result(partial=True)))
        self.assertFalse(benchmark.complete(result(with_runs=[run(0, "exit 1: You've hit your session limit")])))
        judge_failed = [{"name": "fix", "passed": False, "explanation": "grader threw: judge call failed"}]
        self.assertFalse(benchmark.complete(result(without_runs=[run(0, None, judge_failed)])))
        self.assertFalse(benchmark.complete({"cases": []}))
        self.assertFalse(benchmark.complete(result(with_runs=[run(0.2, "timed out after 600s")])))

    def test_check_flag_reads_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            good, bad = Path(tmp, "good.json"), Path(tmp, "bad.json")
            good.write_text(json.dumps(result()))
            bad.write_text("{not json")
            self.assertEqual(benchmark.main(["--check", str(good)]), 0)
            self.assertEqual(benchmark.main(["--check", str(bad)]), 1)
            self.assertEqual(benchmark.main(["--check", str(Path(tmp, "missing.json"))]), 1)


class TriggerReportTest(unittest.TestCase):
    def write(self, scores: dict[str, float], partial: bool = False) -> str:
        handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump({"partial": partial, "cases": [{"name": n, "aggregates": {"score": s}} for n, s in scores.items()]}, handle)
        handle.close()
        self.addCleanup(Path(handle.name).unlink)
        return handle.name

    def report(self, path: str, *extra: str) -> tuple[int, str]:
        out = io.StringIO()
        with redirect_stdout(out):
            code = trigger.main([path, *extra])
        return code, out.getvalue()

    def test_passes_when_rates_meet_the_gate(self) -> None:
        code, text = self.report(self.write({"trig-pos-a": 1, "trig-pos-b": 1, "trig-neg-a": 1}))
        self.assertEqual(code, 0)
        self.assertIn("recall 1.00", text)

    def test_fails_on_misses_and_false_fires(self) -> None:
        code, text = self.report(self.write({"trig-pos-a": 1, "trig-pos-b": 0, "trig-neg-a": 0}))
        self.assertEqual(code, 1)
        self.assertIn("missed: trig-pos-b", text)
        self.assertIn("false fire: trig-neg-a", text)

    def test_partial_run_is_not_trusted(self) -> None:
        code, _ = self.report(self.write({"trig-pos-a": 1, "trig-neg-a": 1}, partial=True))
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
