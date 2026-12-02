import csv
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows
from stock_report.writer import write_inventory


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

    def test_warehouse_policy_overrides_and_falls_back_to_product_reorder_point(self):
        products = [
            {"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 2},
            {"sku": "B", "product_name": "Gadget", "unit_cost_cents": 75, "reorder_point_units": 5},
        ]
        warehouses = [{"warehouse_id": "N", "warehouse_name": "North"}]
        moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 1},
            {"movement_id": "m2", "sku": "B", "warehouse_id": "N", "kind": "receive", "quantity_units": 1},
        ]
        policy = {"thresholds": [
            {"warehouse_id": "N", "sku": "A", "reorder_point_units": 9},
        ]}
        rows = inventory_rows(products, warehouses, moves, policy)
        self.assertEqual(
            [(row["sku"], row["reorder_point_units"]) for row in rows],
            [("A", 9), ("B", 5)],
        )

    def test_csv_writer_creates_output_directory_and_removes_stale_json(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested"
            output.mkdir(parents=True)
            stale = output / "inventory.json"
            stale.write_text("[]\n", encoding="utf-8")
            write_inventory(output, [])
            path = output / "inventory.csv"
            self.assertTrue(output.is_dir())
            self.assertTrue(path.is_file())
            self.assertFalse(stale.exists())
            with path.open(encoding="utf-8", newline="") as stream:
                reader = csv.reader(stream)
                self.assertEqual(next(reader), [
                    "sku",
                    "product_name",
                    "warehouse_id",
                    "warehouse_name",
                    "quantity_units",
                    "movement_count",
                    "unit_cost_cents",
                    "stock_value_cents",
                    "reorder_point_units",
                ])
                self.assertEqual(list(reader), [])


if __name__ == "__main__":
    unittest.main()
