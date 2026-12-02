import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

PRODUCTS = {
    "products": [
        {"sku": "B", "product_name": "Bolt", "unit_cost_cents": 25, "reorder_point_units": 2},
        {"sku": "A", "product_name": "Axle", "unit_cost_cents": 100, "reorder_point_units": 3},
    ]
}
WAREHOUSES = {
    "warehouses": [
        {"warehouse_id": "W2", "warehouse_name": "West"},
        {"warehouse_id": "W1", "warehouse_name": "East"},
    ]
}


class CliTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.directory = Path(self._temp.name)
        self.products = self._write_json("products.json", PRODUCTS)
        self.warehouses = self._write_json("warehouses.json", WAREHOUSES)

    def _write_json(self, name, value):
        path = self.directory / name
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def _write_movements(self, moves):
        path = self.directory / "movements.jsonl"
        path.write_text("".join(json.dumps(move) + "\n" for move in moves), encoding="utf-8")
        return path

    def _run(self, movements, output_name="out"):
        return subprocess.run(
            [
                sys.executable, "-m", "stock_report",
                "--products", str(self.products),
                "--warehouses", str(self.warehouses),
                "--movements", str(movements),
                "--output-dir", str(self.directory / output_name),
            ],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
        )

    def test_writes_sorted_deduplicated_report_and_creates_output_dir(self):
        movements = self._write_movements([
            {"movement_id": "m1", "sku": "A", "warehouse_id": "W2", "kind": "receive", "quantity_units": 3},
            {"movement_id": "m2", "sku": "B", "warehouse_id": "W1", "kind": "ship", "quantity_units": 1},
            {"movement_id": "m3", "sku": "A", "warehouse_id": "W1", "kind": "receive", "quantity_units": 2},
            {"movement_id": "m1", "sku": "B", "warehouse_id": "W1", "kind": "receive", "quantity_units": 99},
            {"movement_id": "m4", "sku": "A", "warehouse_id": "W2", "kind": "ship", "quantity_units": 1},
        ])
        output_dir = self.directory / "nested" / "out"
        result = self._run(movements, "nested/out")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(output_dir.is_dir())
        rows = json.loads((output_dir / "inventory.json").read_text(encoding="utf-8"))
        self.assertEqual(
            [(row["sku"], row["warehouse_id"]) for row in rows],
            [("A", "W1"), ("A", "W2"), ("B", "W1")],
        )
        by_key = {(row["sku"], row["warehouse_id"]): row for row in rows}
        self.assertEqual(by_key[("A", "W1")]["quantity_units"], 2)
        self.assertEqual(by_key[("A", "W2")]["quantity_units"], 2)
        self.assertEqual(by_key[("A", "W2")]["movement_count"], 2)
        self.assertEqual(by_key[("B", "W1")]["movement_count"], 1)
        self.assertEqual(by_key[("B", "W1")]["quantity_units"], -1)
        self.assertEqual(by_key[("A", "W2")]["stock_value_cents"], 200)
        self.assertEqual(by_key[("B", "W1")]["warehouse_name"], "East")
        self.assertEqual(by_key[("A", "W2")]["product_name"], "Axle")

    def test_writes_low_stock_and_warehouse_totals_from_same_rows(self):
        movements = self._write_movements([
            {"movement_id": "m1", "sku": "A", "warehouse_id": "W2", "kind": "receive", "quantity_units": 3},
            {"movement_id": "m2", "sku": "B", "warehouse_id": "W1", "kind": "ship", "quantity_units": 1},
            {"movement_id": "m3", "sku": "A", "warehouse_id": "W1", "kind": "receive", "quantity_units": 2},
            {"movement_id": "m1", "sku": "B", "warehouse_id": "W1", "kind": "receive", "quantity_units": 99},
            {"movement_id": "m4", "sku": "A", "warehouse_id": "W2", "kind": "ship", "quantity_units": 1},
        ])
        result = self._run(movements)
        self.assertEqual(result.returncode, 0, result.stderr)
        output_dir = self.directory / "out"

        low_stock = json.loads((output_dir / "low_stock.json").read_text(encoding="utf-8"))
        self.assertEqual(
            [(row["sku"], row["warehouse_id"]) for row in low_stock],
            [("A", "W1"), ("A", "W2"), ("B", "W1")],
        )

        totals = json.loads((output_dir / "warehouse_totals.json").read_text(encoding="utf-8"))
        self.assertEqual(totals, {
            "W1": {
                "warehouse_name": "East",
                "sku_count": 2,
                "total_units": 1,
                "total_stock_value_cents": 175,
            },
            "W2": {
                "warehouse_name": "West",
                "sku_count": 1,
                "total_units": 2,
                "total_stock_value_cents": 200,
            },
        })

    def test_unknown_product_fails_nonzero(self):
        movements = self._write_movements([
            {"movement_id": "m1", "sku": "Z", "warehouse_id": "W1", "kind": "receive", "quantity_units": 1},
        ])
        self.assertNotEqual(self._run(movements).returncode, 0)

    def test_unknown_warehouse_fails_nonzero(self):
        movements = self._write_movements([
            {"movement_id": "m1", "sku": "A", "warehouse_id": "Z", "kind": "receive", "quantity_units": 1},
        ])
        self.assertNotEqual(self._run(movements).returncode, 0)

    def test_unknown_kind_fails_nonzero(self):
        movements = self._write_movements([
            {"movement_id": "m1", "sku": "A", "warehouse_id": "W1", "kind": "adjust", "quantity_units": 1},
        ])
        self.assertNotEqual(self._run(movements).returncode, 0)


if __name__ == "__main__":
    unittest.main()
