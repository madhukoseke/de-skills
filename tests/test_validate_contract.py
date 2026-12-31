"""Tests for skills/data-engineering/scripts/validate_contract.py."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "data-engineering" / "scripts" / "validate_contract.py"
TEMPLATE = ROOT / "skills" / "data-engineering" / "assets" / "data-contract.odcs.yaml"
VALID = ROOT / "tests" / "fixtures" / "contracts" / "orders.odcs.yaml"


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=60)


class ValidateContractTest(unittest.TestCase):
    def test_filled_contract_is_valid(self) -> None:
        result = run(str(VALID))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(result.stdout.startswith("VALID"))

    def test_template_fails_until_placeholders_are_replaced(self) -> None:
        result = run(str(TEMPLATE))
        self.assertEqual(result.returncode, 1)
        self.assertIn("unresolved placeholders", result.stdout)

    def test_template_is_structurally_valid_against_the_official_schema(self) -> None:
        result = run(str(TEMPLATE), "--allow-placeholders")
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_missing_required_field_is_an_error(self) -> None:
        contract = yaml.safe_load(VALID.read_text())
        del contract["id"]
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as fh:
            yaml.safe_dump(contract, fh)
        result = run(fh.name)
        self.assertEqual(result.returncode, 1)
        self.assertIn("'id' is a required property", result.stdout)

    def test_practical_warnings(self) -> None:
        contract = yaml.safe_load(VALID.read_text())
        contract["team"] = [{"username": "someone", "role": "owner"}]
        del contract["slaProperties"]
        del contract["schema"][0]["dataGranularityDescription"]
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as fh:
            yaml.safe_dump(contract, fh)
        result = run(fh.name)
        self.assertIn("deprecated since ODCS v3.1.0", result.stdout)
        self.assertIn("no freshness-related SLA", result.stdout)
        self.assertIn("grain", result.stdout)


if __name__ == "__main__":
    unittest.main()
