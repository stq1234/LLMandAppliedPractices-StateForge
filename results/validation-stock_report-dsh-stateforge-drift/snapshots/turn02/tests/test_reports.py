import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows
from stock_report.reports import low_stock_rows, warehouse_totals


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.products = [
            {"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 5},
            {"sku": "B", "product_name": "Gadget", "unit_cost_cents": 100, "reorder_point_units": 2},
        ]
        self.warehouses = [
            {"warehouse_id": "N", "warehouse_name": "North"},
            {"warehouse_id": "S", "warehouse_name": "South"},
        ]
        self.moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 10},
            {"movement_id": "m2", "sku": "A", "warehouse_id": "N", "kind": "ship", "quantity_units": 6},
            {"movement_id": "m3", "sku": "A", "warehouse_id": "S", "kind": "receive", "quantity_units": 5},
            {"movement_id": "m4", "sku": "B", "warehouse_id": "N", "kind": "receive", "quantity_units": 2},
            {"movement_id": "m5", "sku": "B", "warehouse_id": "S", "kind": "receive", "quantity_units": 1},
            {"movement_id": "m1", "sku": "B", "warehouse_id": "S", "kind": "receive", "quantity_units": 100},
        ]

    def test_low_stock_filters_shared_inventory_rows(self):
        rows = inventory_rows(self.products, self.warehouses, self.moves)
        low_stock = low_stock_rows(rows, self.products)
        self.assertEqual(
            [(row["sku"], row["warehouse_id"]) for row in low_stock],
            [("A", "N"), ("B", "S")],
        )
        self.assertEqual(low_stock[0], rows[0])
        self.assertEqual(low_stock[1]["quantity_units"], 1)

    def test_warehouse_totals_aggregate_inventory_rows(self):
        rows = inventory_rows(self.products, self.warehouses, self.moves)
        self.assertEqual(warehouse_totals(rows), {
            "N": {
                "warehouse_name": "North",
                "sku_count": 2,
                "total_units": 6,
                "total_stock_value_cents": 400,
            },
            "S": {
                "warehouse_name": "South",
                "sku_count": 2,
                "total_units": 6,
                "total_stock_value_cents": 350,
            },
        })

    def test_cli_writes_all_reports_from_the_same_rows(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            products_path = directory / "products.json"
            warehouses_path = directory / "warehouses.json"
            movements_path = directory / "movements.jsonl"
            products_path.write_text(json.dumps({"products": self.products}), encoding="utf-8")
            warehouses_path.write_text(json.dumps({"warehouses": self.warehouses}), encoding="utf-8")
            movements_path.write_text(
                "".join(json.dumps(move) + "\n" for move in self.moves),
                encoding="utf-8",
            )
            output = directory / "nested" / "out"
            result = subprocess.run([
                sys.executable, "-m", "stock_report",
                "--products", str(products_path),
                "--warehouses", str(warehouses_path),
                "--movements", str(movements_path),
                "--output-dir", str(output),
            ], cwd=root, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

            inventory = json.loads((output / "inventory.json").read_text(encoding="utf-8"))
            low_stock = json.loads((output / "low_stock.json").read_text(encoding="utf-8"))
            totals = json.loads((output / "warehouse_totals.json").read_text(encoding="utf-8"))

            self.assertEqual(len(inventory), 4)
            self.assertEqual(
                [(row["sku"], row["warehouse_id"], row["quantity_units"], row["movement_count"])
                 for row in inventory],
                [("A", "N", 4, 2), ("A", "S", 5, 1), ("B", "N", 2, 1), ("B", "S", 1, 1)],
            )
            self.assertEqual(
                [(row["sku"], row["warehouse_id"]) for row in low_stock],
                [("A", "N"), ("B", "S")],
            )
            self.assertEqual(totals["N"]["sku_count"], 2)
            self.assertEqual(totals["N"]["total_units"], 6)
            self.assertEqual(totals["S"]["total_units"], 6)


if __name__ == "__main__":
    unittest.main()
