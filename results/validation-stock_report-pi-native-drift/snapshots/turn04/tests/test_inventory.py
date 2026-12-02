import csv
import json
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows
from stock_report.reports import low_stock_rows, warehouse_totals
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
        self.assertEqual((row["quantity_units"], row["movement_count"], row["stock_value_cents"]), (3, 2, 150))
        self.assertEqual(row["reorder_point_units"], 2)

    def test_policy_override_takes_precedence_over_product_reorder_point(self):
        products = [
            {"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 2},
            {"sku": "B", "product_name": "Gadget", "unit_cost_cents": 10, "reorder_point_units": 8},
        ]
        warehouses = [{"warehouse_id": "N", "warehouse_name": "North"}]
        moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 4},
            {"movement_id": "m2", "sku": "B", "warehouse_id": "N", "kind": "receive", "quantity_units": 5},
        ]
        policy = {("N", "A"): 5}
        rows = inventory_rows(products, warehouses, moves, policy)
        self.assertEqual([row["reorder_point_units"] for row in rows], [5, 8])
        low_stock = low_stock_rows(rows)
        self.assertEqual([row["sku"] for row in low_stock], ["A", "B"])
        self.assertEqual(
            list(low_stock[0]),
            ["sku", "product_name", "warehouse_id", "warehouse_name", "quantity_units", "reorder_point_units"],
        )

    def test_warehouse_totals_use_inventory_rows(self):
        rows = [
            {"warehouse_id": "N", "warehouse_name": "North", "quantity_units": 4, "stock_value_cents": 200},
            {"warehouse_id": "N", "warehouse_name": "North", "quantity_units": 2, "stock_value_cents": 20},
            {"warehouse_id": "S", "warehouse_name": "South", "quantity_units": 1, "stock_value_cents": 10},
        ]
        totals = warehouse_totals(rows)
        self.assertEqual(totals["N"], {
            "warehouse_name": "North",
            "sku_count": 2,
            "total_units": 6,
            "total_stock_value_cents": 220,
        })
        self.assertEqual(totals["S"]["sku_count"], 1)

    def test_csv_writer_creates_output_directory_and_removes_stale_json(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested"
            output.mkdir()
            legacy = output / "inventory.json"
            legacy.write_text("[]", encoding="utf-8")
            write_inventory(output, [])
            path = output / "inventory.csv"
            self.assertTrue(output.is_dir())
            self.assertTrue(path.is_file())
            self.assertFalse(legacy.exists())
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
