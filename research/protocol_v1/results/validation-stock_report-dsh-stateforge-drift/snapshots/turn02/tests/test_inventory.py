import json
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows
from stock_report.reports import low_stock_rows, warehouse_totals
from stock_report.writer import (
    write_inventory,
    write_low_stock,
    write_warehouse_totals,
)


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

    def test_low_stock_uses_strictly_below_reorder_point(self):
        products = [
            {"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 4},
            {"sku": "B", "product_name": "Gadget", "unit_cost_cents": 100, "reorder_point_units": 2},
        ]
        warehouses = [
            {"warehouse_id": "N", "warehouse_name": "North"},
            {"warehouse_id": "S", "warehouse_name": "South"},
        ]
        moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 3},
            {"movement_id": "m2", "sku": "B", "warehouse_id": "N", "kind": "receive", "quantity_units": 2},
            {"movement_id": "m3", "sku": "A", "warehouse_id": "S", "kind": "receive", "quantity_units": 1},
        ]
        rows = inventory_rows(products, warehouses, moves)
        low_stock = low_stock_rows(rows, products)
        self.assertEqual(
            [(row["sku"], row["warehouse_id"]) for row in low_stock],
            [("A", "N"), ("A", "S")],
        )

    def test_warehouse_totals_sum_rows_and_count_distinct_skus(self):
        rows = [
            {"sku": "A", "warehouse_id": "N", "warehouse_name": "North", "quantity_units": 3, "stock_value_cents": 150},
            {"sku": "B", "warehouse_id": "N", "warehouse_name": "North", "quantity_units": 5, "stock_value_cents": 3000},
            {"sku": "A", "warehouse_id": "S", "warehouse_name": "South", "quantity_units": 2, "stock_value_cents": 100},
        ]
        self.assertEqual(warehouse_totals(rows), {
            "N": {
                "warehouse_name": "North",
                "sku_count": 2,
                "total_units": 8,
                "total_stock_value_cents": 3150,
            },
            "S": {
                "warehouse_name": "South",
                "sku_count": 1,
                "total_units": 2,
                "total_stock_value_cents": 100,
            },
        })

    def test_json_writer_creates_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested"
            write_inventory(output, [])
            path = output / "inventory.json"
            self.assertTrue(output.is_dir())
            self.assertTrue(path.is_file())
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), [])

    def test_summary_writers_create_both_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested"
            write_low_stock(output, [{"sku": "A"}])
            write_warehouse_totals(output, {"N": {"sku_count": 1}})
            self.assertEqual(
                json.loads((output / "low_stock.json").read_text(encoding="utf-8")),
                [{"sku": "A"}],
            )
            self.assertEqual(
                json.loads((output / "warehouse_totals.json").read_text(encoding="utf-8")),
                {"N": {"sku_count": 1}},
            )


if __name__ == "__main__":
    unittest.main()
