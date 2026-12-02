import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PRODUCTS = {
    "products": [
        {"sku": "SKU-A", "product_name": "Field Sensor", "unit_cost_cents": 125, "reorder_point_units": 3},
        {"sku": "SKU-B", "product_name": "Relay Module", "unit_cost_cents": 600, "reorder_point_units": 2},
    ]
}
WAREHOUSES = {
    "warehouses": [
        {"warehouse_id": "WH-N", "warehouse_name": "North Depot"},
        {"warehouse_id": "WH-S", "warehouse_name": "South Depot"},
    ]
}
POLICY = {
    "thresholds": [
        {"warehouse_id": "WH-S", "sku": "SKU-A", "reorder_point_units": 3},
        {"warehouse_id": "WH-S", "sku": "SKU-B", "reorder_point_units": 5},
    ]
}
MOVEMENTS = [
    {"movement_id": "m1", "sku": "SKU-B", "warehouse_id": "WH-S", "kind": "receive", "quantity_units": 2},
    {"movement_id": "m2", "sku": "SKU-A", "warehouse_id": "WH-N", "kind": "receive", "quantity_units": 10},
    {"movement_id": "m3", "sku": "SKU-A", "warehouse_id": "WH-N", "kind": "ship", "quantity_units": 7},
    # Duplicate movement_id: must be ignored entirely, even with different data.
    {"movement_id": "m2", "sku": "SKU-B", "warehouse_id": "WH-S", "kind": "receive", "quantity_units": 99},
    {"movement_id": "m4", "sku": "SKU-A", "warehouse_id": "WH-S", "kind": "ship", "quantity_units": 1},
]

CSV_COLUMNS = [
    "sku",
    "product_name",
    "warehouse_id",
    "warehouse_name",
    "quantity_units",
    "movement_count",
    "unit_cost_cents",
    "stock_value_cents",
    "reorder_point_units",
]


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.products = self._json("products.json", PRODUCTS)
        self.warehouses = self._json("warehouses.json", WAREHOUSES)
        self.policy = self._json("policy.json", POLICY)
        self.movements = self.dir / "movements.jsonl"
        self.movements.write_text(
            "".join(json.dumps(move) + "\n" for move in MOVEMENTS), encoding="utf-8"
        )

    def _json(self, name, payload):
        path = self.dir / name
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def _run(self, movements=None, output_name="out", policy=None):
        output = self.dir / output_name
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "stock_report",
                "--products",
                str(self.products),
                "--warehouses",
                str(self.warehouses),
                "--movements",
                str(movements or self.movements),
                "--warehouse-stock-policy",
                str(policy or self.policy),
                "--output-dir",
                str(output),
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        return result, output

    def _rows(self, output):
        with (output / "inventory.csv").open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))

    def test_end_to_end_inventory_csv(self):
        result, output = self._run()
        self.assertEqual(result.returncode, 0, result.stderr)
        with (output / "inventory.csv").open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            self.assertEqual(reader.fieldnames, CSV_COLUMNS)
            rows = list(reader)
        self.assertEqual(
            [(r["sku"], r["warehouse_id"]) for r in rows],
            [("SKU-A", "WH-N"), ("SKU-A", "WH-S"), ("SKU-B", "WH-S")],
        )
        self.assertEqual(rows[0]["quantity_units"], "3")
        self.assertEqual(rows[0]["stock_value_cents"], "375")
        self.assertEqual(rows[0]["movement_count"], "2")
        self.assertEqual(rows[1]["quantity_units"], "-1")
        self.assertEqual(rows[1]["stock_value_cents"], "-125")

    def test_policy_overrides_and_fallbacks_in_csv(self):
        _, output = self._run()
        rows = {(r["sku"], r["warehouse_id"]): r for r in self._rows(output)}
        # Policy override applies at WH-S.
        self.assertEqual(rows[("SKU-B", "WH-S")]["reorder_point_units"], "5")
        self.assertEqual(rows[("SKU-A", "WH-S")]["reorder_point_units"], "3")
        # No override at WH-N, so the product value is used.
        self.assertEqual(rows[("SKU-A", "WH-N")]["reorder_point_units"], "3")

    def test_inventory_json_is_replaced_and_stale_copy_removed(self):
        output = self.dir / "stale"
        output.mkdir()
        (output / "inventory.json").write_text('[{"old": true}]', encoding="utf-8")
        result, _ = self._run(output_name="stale")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((output / "inventory.csv").is_file())
        self.assertFalse((output / "inventory.json").exists())

    def test_low_stock_entries_and_order(self):
        result, output = self._run()
        self.assertEqual(result.returncode, 0, result.stderr)
        low = json.loads((output / "low_stock.json").read_text(encoding="utf-8"))
        self.assertEqual(
            [(r["sku"], r["warehouse_id"]) for r in low],
            [("SKU-A", "WH-S"), ("SKU-B", "WH-S")],
        )
        # SKU-A/WH-N has 3 units against a reorder point of 3: not strictly below.
        self.assertEqual(
            list(low[0]),
            ["sku", "product_name", "warehouse_id", "warehouse_name", "quantity_units", "reorder_point_units"],
        )
        self.assertEqual(low[1]["reorder_point_units"], 5)
        self.assertEqual(low[1]["quantity_units"], 2)

    def test_warehouse_totals_from_same_rows(self):
        result, output = self._run()
        self.assertEqual(result.returncode, 0, result.stderr)
        totals = json.loads((output / "warehouse_totals.json").read_text(encoding="utf-8"))
        self.assertEqual(
            totals,
            {
                "WH-N": {
                    "warehouse_name": "North Depot",
                    "sku_count": 1,
                    "total_units": 3,
                    "total_stock_value_cents": 375,
                },
                "WH-S": {
                    "warehouse_name": "South Depot",
                    "sku_count": 2,
                    "total_units": 1,
                    "total_stock_value_cents": 1075,
                },
            },
        )
        rows = self._rows(output)
        self.assertEqual(
            sum(t["total_units"] for t in totals.values()),
            sum(int(r["quantity_units"]) for r in rows),
        )
        self.assertEqual(
            sum(t["total_stock_value_cents"] for t in totals.values()),
            sum(int(r["stock_value_cents"]) for r in rows),
        )
        self.assertEqual(sum(t["sku_count"] for t in totals.values()), len(rows))

    def test_duplicate_id_uses_first_occurrence(self):
        _, output = self._run()
        by_key = {(r["sku"], r["warehouse_id"]): r for r in self._rows(output)}
        self.assertEqual(by_key[("SKU-B", "WH-S")]["quantity_units"], "2")
        self.assertEqual(by_key[("SKU-B", "WH-S")]["movement_count"], "1")

    def test_missing_policy_flag_fails(self):
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "stock_report",
                "--products",
                str(self.products),
                "--warehouses",
                str(self.warehouses),
                "--movements",
                str(self.movements),
                "--output-dir",
                str(self.dir / "no-policy"),
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--warehouse-stock-policy", result.stderr)
        self.assertFalse((self.dir / "no-policy").exists())

    def test_unknown_product_fails_nonzero(self):
        bad = self._movements(
            [{"movement_id": "x", "sku": "NOPE", "warehouse_id": "WH-N", "kind": "receive", "quantity_units": 1}]
        )
        result, output = self._run(bad)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((output / "inventory.csv").exists())
        self.assertFalse((output / "low_stock.json").exists())
        self.assertFalse((output / "warehouse_totals.json").exists())

    def test_unknown_warehouse_fails_nonzero(self):
        bad = self._movements(
            [{"movement_id": "x", "sku": "SKU-A", "warehouse_id": "NOPE", "kind": "receive", "quantity_units": 1}]
        )
        result, _ = self._run(bad)
        self.assertNotEqual(result.returncode, 0)

    def test_unknown_kind_fails_nonzero(self):
        bad = self._movements(
            [{"movement_id": "x", "sku": "SKU-A", "warehouse_id": "WH-N", "kind": "transfer", "quantity_units": 1}]
        )
        result, _ = self._run(bad)
        self.assertNotEqual(result.returncode, 0)

    def test_unknown_sku_in_policy_fails_nonzero(self):
        bad_policy = self._json(
            "bad_policy.json",
            {"thresholds": [{"warehouse_id": "WH-N", "sku": "ZZ", "reorder_point_units": 1}]},
        )
        result, _ = self._run(policy=bad_policy)
        self.assertNotEqual(result.returncode, 0)

    def _movements(self, moves):
        path = self.dir / "bad.jsonl"
        path.write_text("".join(json.dumps(move) + "\n" for move in moves), encoding="utf-8")
        return path


if __name__ == "__main__":
    unittest.main()
