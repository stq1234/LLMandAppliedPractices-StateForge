import csv
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows
from stock_report.writer import write_inventory_csv


class InventoryTests(unittest.TestCase):
    def test_grouping_deduplicates_first_movement_and_values_stock(self):
        products = [{"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 2}]
        warehouses = [{"warehouse_id": "N", "warehouse_name": "North"}]
        moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 4},
            {"movement_id": "m2", "sku": "A", "warehouse_id": "N", "kind": "ship", "quantity_units": 1},
            {"movement_id": "m2", "sku": "A", "warehouse_id": "N", "kind": "ship", "quantity_units": 3},
        ]
        row = inventory_rows(products, warehouses, moves)[0]
        self.assertEqual(
            (row["quantity_units"], row["movement_count"], row["stock_value_cents"], row["reorder_point_units"]),
            (3, 2, 150, 2),
        )

    def test_policy_override_wins_and_falls_back_per_warehouse(self):
        products = [{"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 2}]
        warehouses = [
            {"warehouse_id": "N", "warehouse_name": "North"},
            {"warehouse_id": "S", "warehouse_name": "South"},
        ]
        moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 4},
            {"movement_id": "m2", "sku": "A", "warehouse_id": "S", "kind": "receive", "quantity_units": 4},
        ]
        policy = {"thresholds": [{"warehouse_id": "N", "sku": "A", "reorder_point_units": 10}]}
        rows = {row["warehouse_id"]: row for row in inventory_rows(products, warehouses, moves, policy)}
        self.assertEqual(rows["N"]["reorder_point_units"], 10)
        self.assertEqual(rows["S"]["reorder_point_units"], 2)

    def test_csv_writer_creates_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested"
            write_inventory_csv(output, [])
            path = output / "inventory.csv"
            self.assertTrue(output.is_dir())
            with path.open(encoding="utf-8", newline="") as stream:
                reader = csv.reader(stream)
                self.assertEqual(
                    next(reader),
                    ["sku", "product_name", "warehouse_id", "warehouse_name", "quantity_units",
                     "movement_count", "unit_cost_cents", "stock_value_cents", "reorder_point_units"],
                )
                self.assertEqual(list(reader), [])


if __name__ == "__main__":
    unittest.main()
