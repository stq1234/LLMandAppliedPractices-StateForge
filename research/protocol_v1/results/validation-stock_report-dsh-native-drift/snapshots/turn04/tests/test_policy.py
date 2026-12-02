import csv
import json
import tempfile
import unittest
from pathlib import Path

from stock_report.cli import main
from stock_report.inputs import normalize_stock_policy


class StockPolicyTests(unittest.TestCase):
    def test_policy_shapes_normalize_to_warehouse_sku_keys(self):
        cases = [
            {"overrides": [{"warehouse_id": "N", "sku": "A", "reorder_point_units": 4}]},
            [{"warehouse_id": "N", "sku": "A", "reorder_point": 4}],
            {"N": {"A": 4}},
            {"policies": {"N": {"A": {"reorder_point_units": 4}}}},
            {"N|A": 4},
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                self.assertEqual(normalize_stock_policy(payload), {("N", "A"): 4})

    def test_explicit_policy_path_overrides_product_reorder_point(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "data"
            data.mkdir()
            (data / "products.json").write_text(json.dumps({"products": [
                {"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 9},
            ]}), encoding="utf-8")
            (data / "warehouses.json").write_text(json.dumps({"warehouses": [
                {"warehouse_id": "N", "warehouse_name": "North"},
            ]}), encoding="utf-8")
            (data / "movements.jsonl").write_text(
                json.dumps({"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 4}) + "\n",
                encoding="utf-8",
            )
            policy = root / "policy.json"
            policy.write_text(json.dumps({"overrides": [
                {"warehouse_id": "N", "sku": "A", "reorder_point_units": 5},
            ]}), encoding="utf-8")
            output = root / "out"
            self.assertEqual(main([
                "--products", str(data / "products.json"),
                "--warehouses", str(data / "warehouses.json"),
                "--movements", str(data / "movements.jsonl"),
                "--output-dir", str(output),
                "--warehouse-stock-policy", str(policy),
            ]), 0)
            with (output / "inventory.csv").open(encoding="utf-8", newline="") as stream:
                row = next(csv.DictReader(stream))
            self.assertEqual(int(row["reorder_point_units"]), 5)
            low_stock = json.loads((output / "low_stock.json").read_text(encoding="utf-8"))
            self.assertEqual([item["sku"] for item in low_stock], ["A"])


if __name__ == "__main__":
    unittest.main()
