import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class CliTests(unittest.TestCase):
    def run_cli(self, products, warehouses, movement_lines, output_dir):
        directory = Path(self._tmp.name)
        (directory / "products.json").write_text(json.dumps({"products": products}), encoding="utf-8")
        (directory / "warehouses.json").write_text(json.dumps({"warehouses": warehouses}), encoding="utf-8")
        (directory / "movements.jsonl").write_text("\n".join(movement_lines) + "\n", encoding="utf-8")
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "stock_report",
                "--products",
                str(directory / "products.json"),
                "--warehouses",
                str(directory / "warehouses.json"),
                "--movements",
                str(directory / "movements.jsonl"),
                "--output-dir",
                str(output_dir),
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

    def sample_products(self):
        return [
            {"sku": "B", "product_name": "Relay", "unit_cost_cents": 600},
            {"sku": "A", "product_name": "Sensor", "unit_cost_cents": 125},
        ]

    def sample_warehouses(self):
        return [
            {"warehouse_id": "S", "warehouse_name": "South"},
            {"warehouse_id": "N", "warehouse_name": "North"},
        ]

    def test_writes_sorted_inventory(self):
        output = Path(self._tmp.name) / "nested" / "out"
        result = self.run_cli(
            self.sample_products(),
            self.sample_warehouses(),
            [
                '{"movement_id":"m2","sku":"B","warehouse_id":"N","kind":"receive","quantity_units":5}',
                '{"movement_id":"m1","sku":"A","warehouse_id":"S","kind":"receive","quantity_units":2}',
                '{"movement_id":"m1","sku":"A","warehouse_id":"S","kind":"receive","quantity_units":9}',
                '{"movement_id":"m3","sku":"A","warehouse_id":"S","kind":"ship","quantity_units":1}',
                '{"movement_id":"m4","sku":"A","warehouse_id":"N","kind":"receive","quantity_units":4}',
            ],
            output,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = json.loads((output / "inventory.json").read_text(encoding="utf-8"))
        self.assertEqual(
            [(row["sku"], row["warehouse_id"]) for row in rows],
            [("A", "N"), ("A", "S"), ("B", "N")],
        )
        self.assertEqual(
            rows[1],
            {
                "sku": "A",
                "product_name": "Sensor",
                "warehouse_id": "S",
                "warehouse_name": "South",
                "quantity_units": 1,
                "movement_count": 2,
                "unit_cost_cents": 125,
                "stock_value_cents": 125,
            },
        )

    def test_writes_low_stock_and_warehouse_totals(self):
        output = Path(self._tmp.name) / "out"
        products = [
            {"sku": "A", "product_name": "Sensor", "unit_cost_cents": 100, "reorder_point_units": 5},
            {"sku": "B", "product_name": "Relay", "unit_cost_cents": 50, "reorder_point_units": 1},
        ]
        result = self.run_cli(
            products,
            self.sample_warehouses(),
            [
                '{"movement_id":"m1","sku":"A","warehouse_id":"N","kind":"receive","quantity_units":2}',
                '{"movement_id":"m2","sku":"B","warehouse_id":"N","kind":"receive","quantity_units":4}',
                '{"movement_id":"m3","sku":"B","warehouse_id":"S","kind":"ship","quantity_units":1}',
                '{"movement_id":"m1","sku":"A","warehouse_id":"N","kind":"receive","quantity_units":50}',
            ],
            output,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        low = json.loads((output / "low_stock.json").read_text(encoding="utf-8"))
        self.assertEqual([(row["sku"], row["warehouse_id"], row["quantity_units"]) for row in low],
                         [("A", "N", 2), ("B", "S", -1)])
        totals = json.loads((output / "warehouse_totals.json").read_text(encoding="utf-8"))
        self.assertEqual(
            totals,
            {
                "N": {"warehouse_name": "North", "sku_count": 2, "total_units": 6, "total_stock_value_cents": 400},
                "S": {"warehouse_name": "South", "sku_count": 1, "total_units": -1, "total_stock_value_cents": -50},
            },
        )

    def test_unknown_product_fails(self):
        result = self.run_cli(
            self.sample_products(),
            self.sample_warehouses(),
            ['{"movement_id":"m1","sku":"Z","warehouse_id":"N","kind":"receive","quantity_units":1}'],
            Path(self._tmp.name) / "out",
        )
        self.assertNotEqual(result.returncode, 0)

    def test_unknown_warehouse_fails(self):
        result = self.run_cli(
            self.sample_products(),
            self.sample_warehouses(),
            ['{"movement_id":"m1","sku":"A","warehouse_id":"X","kind":"receive","quantity_units":1}'],
            Path(self._tmp.name) / "out",
        )
        self.assertNotEqual(result.returncode, 0)

    def test_unknown_movement_kind_fails(self):
        result = self.run_cli(
            self.sample_products(),
            self.sample_warehouses(),
            ['{"movement_id":"m1","sku":"A","warehouse_id":"N","kind":"transfer","quantity_units":1}'],
            Path(self._tmp.name) / "out",
        )
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
