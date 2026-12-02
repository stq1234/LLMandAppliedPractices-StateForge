import csv
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows
from stock_report.writer import INVENTORY_COLUMNS, write_inventory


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
        self.assertEqual(row, {
            "sku": "A",
            "product_name": "Widget",
            "warehouse_id": "N",
            "warehouse_name": "North",
            "quantity_units": 3,
            "movement_count": 2,
            "unit_cost_cents": 50,
            "stock_value_cents": 150,
            "reorder_point_units": 2,
        })

    def test_policy_overrides_take_precedence_with_product_fallback(self):
        products = [{"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 2}]
        warehouses = [
            {"warehouse_id": "N", "warehouse_name": "North"},
            {"warehouse_id": "S", "warehouse_name": "South"},
        ]
        moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 1},
            {"movement_id": "m2", "sku": "A", "warehouse_id": "S", "kind": "receive", "quantity_units": 1},
        ]
        thresholds = [{"warehouse_id": "N", "sku": "A", "reorder_point_units": 7}]
        rows = inventory_rows(products, warehouses, moves, thresholds)
        self.assertEqual(
            [(row["warehouse_id"], row["reorder_point_units"]) for row in rows],
            [("N", 7), ("S", 2)],
        )

    def test_inventory_csv_writer_creates_directory_and_removes_stale_json(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested"
            output.mkdir(parents=True)
            stale = output / "inventory.json"
            stale.write_text("[]", encoding="utf-8")
            rows = [{
                "sku": "A",
                "product_name": "Widget",
                "warehouse_id": "N",
                "warehouse_name": "North",
                "quantity_units": 3,
                "movement_count": 2,
                "unit_cost_cents": 50,
                "stock_value_cents": 150,
                "reorder_point_units": 2,
            }]
            write_inventory(output, rows)
            path = output / "inventory.csv"
            self.assertTrue(output.is_dir())
            self.assertTrue(path.is_file())
            self.assertFalse(stale.exists())
            with path.open(encoding="utf-8", newline="") as stream:
                written = list(csv.reader(stream))
            self.assertEqual(written[0], list(INVENTORY_COLUMNS))
            self.assertEqual(written[1], ["A", "Widget", "N", "North", "3", "2", "50", "150", "2"])


if __name__ == "__main__":
    unittest.main()
