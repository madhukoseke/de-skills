import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/data-engineering/scripts/dbt_evidence.py"


class ArtifactTests(unittest.TestCase):
    def run_tool(self, manifest, results):
        with tempfile.TemporaryDirectory() as folder:
            for name, data in [("manifest", manifest), ("run_results", results)]:
                Path(folder, name + ".json").write_text(json.dumps(data))
            return subprocess.run([sys.executable, str(SCRIPT), folder], capture_output=True, text=True)

    def test_failed_test_exposes_consumers_without_claiming_they_failed(self):
        manifest = {"nodes": {"orders": {}, "test": {"resource_type": "test", "attached_node": "orders"},
                              "daily": {}, "weekly": {}},
                    "child_map": {"orders": ["test", "daily"], "daily": ["weekly"]}}
        result = self.run_tool(manifest, {"results": [
            {"unique_id": "test", "status": "fail", "message": "sensitive-row"},
            {"unique_id": "daily", "status": "skipped"}]})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("sensitive-row", result.stdout)
        data = json.loads(result.stdout)
        self.assertTrue(data["warnings"])
        self.assertEqual(data["failures"][0]["potential_downstream"],
                         {"daily": "skipped", "weekly": "not_observed"})

    def test_mixed_runs_are_rejected(self):
        result = self.run_tool({"nodes": {}, "metadata": {"invocation_id": "old"}},
                               {"results": [], "metadata": {"invocation_id": "new"}})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Invocation IDs differ", result.stderr)
