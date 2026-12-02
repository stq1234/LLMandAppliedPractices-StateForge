import csv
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
        self.thresholds = [
            {"warehouse_id": "N", "sku": "A", "reorder_point_units": 6},
            {"warehouse_id": "S", "sku": "A", "reorder_point_units": 3},
        ]

    def test_inventory_rows_resolve_policy_overrides_and_fallbacks(self):
        rows = inventory_rows(self.products, self.warehouses, self.moves, self.thresholds)
        self.assertEqual(
            [(row["sku"], row["warehouse_id"], row["reorder_point_units"]) for row in rows],
            [("A", "N", 6), ("A", "S", 3), ("B", "N", 2), ("B", "S", 2)],
        )

    def test_low_stock_has_exact_fields_and_retains_inventory_order(self):
        rows = inventory_rows(self.products, self.warehouses, self.moves, self.thresholds)
        low_stock = low_stock_rows(rows)
        self.assertEqual(low_stock, [
            {
                "sku": "A",
                "product_name": "Widget",
                "warehouse_id": "N",
                "warehouse_name": "North",
                "quantity_units": 4,
                "reorder_point_units": 6,
            },
            {
                "sku": "B",
                "product_name": "Gadget",
                "warehouse_id": "S",
                "warehouse_name": "South",
                "quantity_units": 1,
                "reorder_point_units": 2,
            },
        ])

    def test_low_stock_is_strictly_below_the_threshold(self):
        rows = inventory_rows(self.products, self.warehouses, self.moves, self.thresholds)
        low_stock = low_stock_rows(rows)
        self.assertNotIn(("B", "N"), [(row["sku"], row["warehouse_id"]) for row in low_stock])

    def test_warehouse_totals_aggregate_inventory_rows(self):
        rows = inventory_rows(self.products, self.warehouses, self.moves, self.thresholds)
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

    def test_cli_writes_csv_and_reports_and_removes_stale_json(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            products_path = directory / "products.json"
            warehouses_path = directory / "warehouses.json"
            movements_path = directory / "movements.jsonl"
            policy_path = directory / "policy.json"
            products_path.write_text(json.dumps({"products": self.products}), encoding="utf-8")
            warehouses_path.write_text(json.dumps({"warehouses": self.warehouses}), encoding="utf-8")
            movements_path.write_text(
                "".join(json.dumps(move) + "\n" for move in self.moves),
                encoding="utf-8",
            )
            policy_path.write_text(json.dumps({"thresholds": self.thresholds}), encoding="utf-8")
            output = directory / "nested" / "out"
            output.mkdir(parents=True)
            stale = output / "inventory.json"
            stale.write_text("[]", encoding="utf-8")

            result = subprocess.run([
                sys.executable, "-m", "stock_report",
                "--products", str(products_path),
                "--warehouses", str(warehouses_path),
                "--movements", str(movements_path),
                "--warehouse-stock-policy", str(policy_path),
                "--output-dir", str(output),
            ], cwd=root, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(stale.exists())

            with (output / "inventory.csv").open(encoding="utf-8", newline="") as stream:
                inventory = list(csv.reader(stream))
            self.assertEqual(inventory, [
                ["sku", "product_name", "warehouse_id", "warehouse_name", "quantity_units",
                 "movement_count", "unit_cost_cents", "stock_value_cents", "reorder_point_units"],
                ["A", "Widget", "N", "North", "4", "2", "50", "200", "6"],
                ["A", "Widget", "S", "South", "5", "1", "50", "250", "3"],
                ["B", "Gadget", "N", "North", "2", "1", "100", "200", "2"],
                ["B", "Gadget", "S", "South", "1", "1", "100", "100", "2"],
            ])

            low_stock = json.loads((output / "low_stock.json").read_text(encoding="utf-8"))
            self.assertEqual(
                [(row["sku"], row["warehouse_id"], row["reorder_point_units"]) for row in low_stock],
                [("A", "N", 6), ("B", "S", 2)],
            )
            totals = json.loads((output / "warehouse_totals.json").read_text(encoding="utf-8"))
            self.assertEqual(totals["N"]["total_units"], 6)
            self.assertEqual(totals["S"]["total_units"], 6)


if __name__ == "__main__":
    unittest.main()
