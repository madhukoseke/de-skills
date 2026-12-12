import tempfile
import unittest
from pathlib import Path

import duckdb

from evals import ade_smoke


class SmokeTest(unittest.TestCase):
    def test_validate_dataset_before_opening(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "invalid"
            path.write_text("unverified")
            with self.assertRaises(ValueError):
                ade_smoke.verify(path, ade_smoke.DATABASE)

    def test_probe_exact_seed_keys_and_preserve_sources(self):
        with duckdb.connect(":memory:", config={"enable_external_access": False}) as db:
            db.execute("create table customer as select * from (values (1), (1)) t(id)")
            db.execute("create table products as select * from (values (1, '1'), (2, '2;3')) t(id,supplier_ids)")
            db.execute("""create table inventory_transactions as
                          select * from (values (10,1), (11,2)) t(id,product_id)""")
            expected = {"003": [{"customer_id": "1"}],
                        "004": [{"inventory_id": "10", "product_id": "1"},
                                {"inventory_id": "11", "product_id": ""}],
                        "005": [{"inventory_id": "10"}, {"inventory_id": "11"}]}
            result = ade_smoke.grade(db, expected)
            self.assertEqual(result["003"]["surplus"], 1)
            self.assertEqual(result["004_inner"], dict(rows=1, missing=1))
            self.assertEqual(result["004_left"], dict(rows=2, missing=0))
            self.assertEqual(result["005"]["rows"], 3)
            self.assertEqual(db.execute("select count(*) from inventory_transactions").fetchone(), (2,))
