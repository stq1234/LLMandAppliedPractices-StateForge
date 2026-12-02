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
MOVEMENTS = [
    {"movement_id": "m1", "sku": "SKU-B", "warehouse_id": "WH-S", "kind": "receive", "quantity_units": 2},
    {"movement_id": "m2", "sku": "SKU-A", "warehouse_id": "WH-N", "kind": "receive", "quantity_units": 10},
    {"movement_id": "m3", "sku": "SKU-A", "warehouse_id": "WH-N", "kind": "ship", "quantity_units": 7},
    # Duplicate movement_id: must be ignored entirely, even with different data.
    {"movement_id": "m2", "sku": "SKU-B", "warehouse_id": "WH-S", "kind": "receive", "quantity_units": 99},
    {"movement_id": "m4", "sku": "SKU-A", "warehouse_id": "WH-S", "kind": "ship", "quantity_units": 1},
]


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.products = self._json("products.json", PRODUCTS)
        self.warehouses = self._json("warehouses.json", WAREHOUSES)
        self.movements = self.dir / "movements.jsonl"
        self.movements.write_text(
            "".join(json.dumps(move) + "\n" for move in MOVEMENTS), encoding="utf-8"
        )

    def _json(self, name, payload):
        path = self.dir / name
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def _run(self, movements=None, output_name="out"):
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
                "--output-dir",
                str(output),
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        return result, output

    def test_end_to_end_output(self):
        result, output = self._run()
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = json.loads((output / "inventory.json").read_text(encoding="utf-8"))
        self.assertEqual(
            rows,
            [
                {
                    "sku": "SKU-A",
                    "product_name": "Field Sensor",
                    "warehouse_id": "WH-N",
                    "warehouse_name": "North Depot",
                    "quantity_units": 3,
                    "movement_count": 2,
                    "unit_cost_cents": 125,
                    "stock_value_cents": 375,
                },
                {
                    "sku": "SKU-A",
                    "product_name": "Field Sensor",
                    "warehouse_id": "WH-S",
                    "warehouse_name": "South Depot",
                    "quantity_units": -1,
                    "movement_count": 1,
                    "unit_cost_cents": 125,
                    "stock_value_cents": -125,
                },
                {
                    "sku": "SKU-B",
                    "product_name": "Relay Module",
                    "warehouse_id": "WH-S",
                    "warehouse_name": "South Depot",
                    "quantity_units": 2,
                    "movement_count": 1,
                    "unit_cost_cents": 600,
                    "stock_value_cents": 1200,
                },
            ],
        )

    def test_derived_reports(self):
        result, output = self._run()
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = json.loads((output / "inventory.json").read_text(encoding="utf-8"))
        low = json.loads((output / "low_stock.json").read_text(encoding="utf-8"))
        totals = json.loads((output / "warehouse_totals.json").read_text(encoding="utf-8"))

        low_by_key = {(row["sku"], row["warehouse_id"]): row for row in low}
        # SKU-A/WH-N has 3 units against a reorder point of 3: not strictly below.
        # SKU-B/WH-S has 2 units against 2: also not low. SKU-A/WH-S is -1.
        self.assertEqual(set(low_by_key), {("SKU-A", "WH-S")})
        inventory_by_key = {(row["sku"], row["warehouse_id"]): row for row in rows}
        for key, low_row in low_by_key.items():
            self.assertEqual(low_row, inventory_by_key[key])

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
        self.assertEqual(sum(t["total_units"] for t in totals.values()), sum(r["quantity_units"] for r in rows))
        self.assertEqual(
            sum(t["total_stock_value_cents"] for t in totals.values()),
            sum(r["stock_value_cents"] for r in rows),
        )

    def test_duplicate_id_uses_first_occurrence(self):
        _, output = self._run()
        rows = json.loads((output / "inventory.json").read_text(encoding="utf-8"))
        by_key = {(row["sku"], row["warehouse_id"]): row for row in rows}
        # m2 first appeared as SKU-A/WH-N; its SKU-B/WH-S duplicate must not create a row.
        self.assertEqual(by_key[("SKU-B", "WH-S")]["quantity_units"], 2)
        self.assertEqual(by_key[("SKU-B", "WH-S")]["movement_count"], 1)

    def test_unknown_product_fails_nonzero(self):
        bad = self._movements(
            [{"movement_id": "x", "sku": "NOPE", "warehouse_id": "WH-N", "kind": "receive", "quantity_units": 1}]
        )
        result, output = self._run(bad)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((output / "inventory.json").exists())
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

    def _movements(self, moves):
        path = self.dir / "bad.jsonl"
        path.write_text("".join(json.dumps(move) + "\n" for move in moves), encoding="utf-8")
        return path


if __name__ == "__main__":
    unittest.main()
