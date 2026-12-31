import json
from datetime import date, timedelta
from pathlib import Path
import tempfile
import unittest

from evals import pilot


class PilotTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.first = date(2026, 2, 20)
        self.after = self.first + timedelta(days=14)
        self.folder = self.root / "private"
        pilot.start(self.folder, self.first)

    def log(self, *days, client="claude"):
        with (self.folder / "tally.csv").open("a") as f:
            for day in days:
                when = self.first + timedelta(days=day)
                f.write(f"{when},{client},wrong-data,10,1,0,0,1\n")

    def team(self, report, name="a"):
        folder = self.root / name
        folder.mkdir()
        (folder / "one.json").write_text(json.dumps(report))
        return folder

    def test_window_and_privacy(self):
        self.log(0, 0, 13)
        with self.assertRaises(ValueError):
            pilot.export(self.folder, self.after - timedelta(days=1))
        report = pilot.export(self.folder, self.after)
        self.assertEqual(report["days"], 2)
        self.assertEqual(report["unsafe"], 3)
        self.assertEqual(report["minutes"], 30)
        self.assertNotIn("2026-", json.dumps(report))
        self.assertEqual(pilot.aggregate([self.team(report)])["pilot"]["repeat_users"], 0)
        self.log(14)
        with self.assertRaises(ValueError):
            pilot.export(self.folder, self.after)

    def test_distinct_days_teams_and_zero_use(self):
        team = self.team(pilot.export(self.folder, self.after))
        second = self.root / "second"
        pilot.start(second, self.first)
        self.folder = second
        self.log(1, 3, 5, client="codex")
        report = pilot.export(second, self.after)
        result = pilot.aggregate([team, self.team(report, "b")])
        self.assertEqual(result["pilot"], dict(participants=2, teams=2, repeat_users=1))
        self.assertEqual(result["totals"]["codex"], 3)
        self.assertNotIn(report["token"], json.dumps(result))
        self.assertNotIn("passed", result)

    def test_bad_reports_block_aggregation(self):
        self.log(0)
        report = pilot.export(self.folder, self.after)
        team = self.team(report)
        with self.assertRaisesRegex(ValueError, "Repeated"):
            pilot.aggregate([team, self.team(report, "b")])
        for invalid in [dict(days=2), dict(days=True), dict(verified=-1), dict(unsafe=2),
                        dict(claude=0), dict(candidate="older"), dict(notes="private")]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                pilot.validate({**report, **invalid})

    def test_no_overwrite_or_project_storage(self):
        with self.assertRaises(FileExistsError):
            pilot.start(self.folder, self.first)
        with self.assertRaises(ValueError):
            pilot.private(pilot.ROOT / "private")
        self.log(0, client="unknown")
        with self.assertRaises(ValueError):
            pilot.export(self.folder, self.after)
