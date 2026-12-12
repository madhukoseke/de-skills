"""Tests for skills/data-engineering/scripts/file_layout_report.py."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "data-engineering" / "scripts" / "file_layout_report.py"
spec = importlib.util.spec_from_file_location("file_layout_report", SCRIPT)
assert spec is not None and spec.loader is not None
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)

MIB = 1024 ** 2


def s3_listing() -> str:
    lines = []
    for day in range(1, 4):  # three partitions of many 2 MiB files
        for i in range(200):
            lines.append(f"2026-10-0{day} 01:00:00    {2 * MIB} orders/order_date=2026-10-0{day}/part-{i:05d}.parquet")
    lines.append(f"2026-10-04 01:00:00  {600 * MIB} orders/order_date=2026-10-04/part-00000.parquet")
    lines.append("2026-10-04 01:00:00        512 orders/_delta_log/00000000000000000010.json")
    return "\n".join(lines) + "\n"


def run(argv: list[str]) -> tuple[int, str]:
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        code = module.main(argv)
    return code, out.getvalue()


class FileLayoutReportTest(unittest.TestCase):
    def write(self, text: str) -> str:
        fh = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False)
        fh.write(text)
        fh.close()
        return fh.name

    def test_s3_listing_flags_small_files_and_excludes_metadata(self) -> None:
        code, out = run([self.write(s3_listing()), "--format", "json"])
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(report["data_files"], 601)
        self.assertEqual(report["metadata_files"], 1)
        self.assertEqual(report["partitions"], 4)
        self.assertTrue(any(f.startswith("SMALL FILES") for f in report["flags"]))
        self.assertEqual(report["top_partitions_by_files"][0]["files"], 200)
        # 200 × 2 MiB per day compacts into two 256 MiB files; the 600 MiB day into three.
        self.assertEqual(report["files_after_compaction_at_target"], 2 * 3 + 3)

    def test_gcloud_and_hdfs_formats(self) -> None:
        gcs = (f"  {4 * MIB}  2026-10-01T01:00:00Z  gs://lake/events/dt=2026-10-01/a.parquet\n"
               f"  {4 * MIB}  2026-10-01T01:00:00Z  gs://lake/events/dt=2026-10-01/b.parquet\n"
               "TOTAL: 2 objects, 8388608 bytes (8 MiB)\n")
        hdfs = (f"-rw-r--r--   3 etl hadoop   {300 * MIB} 2026-10-01 01:00 /warehouse/events/dt=2026-10-01/c.orc\n"
                "drwxr-xr-x   - etl hadoop          0 2026-10-01 01:00 /warehouse/events/dt=2026-10-01\n")
        for text, expected in ((gcs, 2), (hdfs, 1)):
            code, out = run([self.write(text), "--format", "json"])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["data_files"], expected)

    def test_local_directory(self) -> None:
        root = Path(tempfile.mkdtemp())
        (root / "dt=2026-10-01").mkdir()
        for i in range(3):
            (root / "dt=2026-10-01" / f"f{i}.parquet").write_bytes(b"x" * 1024)
        code, out = run([str(root), "--format", "json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["data_files"], 3)

    def test_markdown_output(self) -> None:
        code, out = run([self.write(s3_listing())])
        self.assertEqual(code, 0)
        self.assertIn("# File layout report", out)
        self.assertIn("SMALL FILES", out)

    def test_unrecognized_input(self) -> None:
        code, _ = run([self.write("hello\nworld\n")])
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
