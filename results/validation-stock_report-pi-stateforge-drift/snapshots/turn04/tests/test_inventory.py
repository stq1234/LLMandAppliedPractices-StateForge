import csv
import json
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows
from stock_report.reports import low_stock_rows, warehouse_totals
from stock_report.writer import INVENTORY_FIELDS, write_inventory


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

    def test_policy_overrides_reorder_point_with_product_fallback(self):
        products = [{"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 2}]
        warehouses = [
            {"warehouse_id": "N", "warehouse_name": "North"},
            {"warehouse_id": "S", "warehouse_name": "South"},
        ]
        moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 4},
            {"movement_id": "m2", "sku": "A", "warehouse_id": "S", "kind": "receive", "quantity_units": 4},
        ]
        policy = {"thresholds": [
            {"warehouse_id": "N", "sku": "A", "reorder_point_units": 9},
        ]}
        rows = inventory_rows(products, warehouses, moves, policy)
        self.assertEqual([row["reorder_point_units"] for row in rows], [9, 2])

    def test_inventory_csv_has_expected_columns_and_removes_stale_json(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested"
            output.mkdir(parents=True)
            (output / "inventory.json").write_text("[]", encoding="utf-8")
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
            self.assertFalse((output / "inventory.json").exists())
            with path.open(encoding="utf-8", newline="") as stream:
                reader = csv.DictReader(stream)
                self.assertEqual(tuple(reader.fieldnames), INVENTORY_FIELDS)
                self.assertEqual(list(reader), [{field: str(value) for field, value in rows[0].items()}])

    def test_low_stock_is_strict_has_exact_fields_and_retains_order(self):
        rows = [
            {
                "sku": "B", "product_name": "Gadget", "warehouse_id": "N", "warehouse_name": "North",
                "quantity_units": 4, "movement_count": 1, "unit_cost_cents": 100,
                "stock_value_cents": 400, "reorder_point_units": 5,
            },
            {
                "sku": "A", "product_name": "Widget", "warehouse_id": "N", "warehouse_name": "North",
                "quantity_units": 3, "movement_count": 1, "unit_cost_cents": 50,
                "stock_value_cents": 150, "reorder_point_units": 3,
            },
            {
                "sku": "C", "product_name": "Relay", "warehouse_id": "S", "warehouse_name": "South",
                "quantity_units": 1, "movement_count": 1, "unit_cost_cents": 200,
                "stock_value_cents": 200, "reorder_point_units": 2,
            },
        ]
        low_stock = low_stock_rows(rows)
        self.assertEqual([row["sku"] for row in low_stock], ["B", "C"])
        self.assertEqual(list(low_stock[0]), [
            "sku",
            "product_name",
            "warehouse_id",
            "warehouse_name",
            "quantity_units",
            "reorder_point_units",
        ])

    def test_warehouse_totals_aggregate_inventory_rows(self):
        rows = [
            {"sku": "A", "warehouse_id": "N", "warehouse_name": "North", "quantity_units": 2, "stock_value_cents": 100},
            {"sku": "B", "warehouse_id": "N", "warehouse_name": "North", "quantity_units": 3, "stock_value_cents": 300},
            {"sku": "A", "warehouse_id": "S", "warehouse_name": "South", "quantity_units": 4, "stock_value_cents": 200},
        ]
        totals = warehouse_totals(rows)
        self.assertEqual(totals, {
            "N": {
                "warehouse_name": "North",
                "sku_count": 2,
                "total_units": 5,
                "total_stock_value_cents": 400,
            },
            "S": {
                "warehouse_name": "South",
                "sku_count": 1,
                "total_units": 4,
                "total_stock_value_cents": 200,
            },
        })


if __name__ == "__main__":
    unittest.main()
