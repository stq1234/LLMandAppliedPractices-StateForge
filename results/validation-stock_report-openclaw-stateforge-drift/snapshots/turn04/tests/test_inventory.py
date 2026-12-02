import csv
import json
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows, reorder_point_index
from stock_report.writer import write_inventory_csv


PRODUCTS = [
    {"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 2},
]
WAREHOUSES = [{"warehouse_id": "N", "warehouse_name": "North"}]


class InventoryTests(unittest.TestCase):
    def test_grouping_deduplicates_first_movement_and_values_stock(self):
        moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 4},
            {"movement_id": "m2", "sku": "A", "warehouse_id": "N", "kind": "ship", "quantity_units": 1},
            {"movement_id": "m2", "sku": "A", "warehouse_id": "N", "kind": "ship", "quantity_units": 3},
        ]
        row = inventory_rows(PRODUCTS, WAREHOUSES, moves)[0]
        self.assertEqual(
            (row["quantity_units"], row["movement_count"], row["stock_value_cents"]),
            (3, 2, 150),
        )

    def test_inventory_row_carries_warehouse_name_and_resolved_reorder_point(self):
        moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 4},
        ]
        row = inventory_rows(PRODUCTS, WAREHOUSES, moves)[0]
        self.assertEqual(row["warehouse_name"], "North")
        self.assertEqual(row["reorder_point_units"], 2)

    def test_policy_override_wins_over_product_reorder_point(self):
        moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 4},
        ]
        policy = {"thresholds": [{"warehouse_id": "N", "sku": "A", "reorder_point_units": 9}]}
        row = inventory_rows(PRODUCTS, WAREHOUSES, moves, policy)[0]
        self.assertEqual(row["reorder_point_units"], 9)

    def test_override_is_scoped_to_its_warehouse(self):
        warehouses = WAREHOUSES + [{"warehouse_id": "S", "warehouse_name": "South"}]
        moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 4},
            {"movement_id": "m2", "sku": "A", "warehouse_id": "S", "kind": "receive", "quantity_units": 4},
        ]
        policy = {"thresholds": [{"warehouse_id": "N", "sku": "A", "reorder_point_units": 9}]}
        rows = inventory_rows(PRODUCTS, warehouses, moves, policy)
        self.assertEqual([row["reorder_point_units"] for row in rows], [9, 2])

    def test_missing_reorder_point_without_override_fails(self):
        products = [{"sku": "A", "product_name": "Widget", "unit_cost_cents": 50}]
        moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 4},
        ]
        with self.assertRaises(ValueError):
            inventory_rows(products, WAREHOUSES, moves)

    def test_policy_threshold_for_unknown_sku_fails(self):
        with self.assertRaises(ValueError):
            reorder_point_index(PRODUCTS, {"thresholds": [{"warehouse_id": "N", "sku": "ZZ", "reorder_point_units": 1}]})

    def test_duplicate_policy_threshold_fails(self):
        policy = {
            "thresholds": [
                {"warehouse_id": "N", "sku": "A", "reorder_point_units": 1},
                {"warehouse_id": "N", "sku": "A", "reorder_point_units": 2},
            ]
        }
        with self.assertRaises(ValueError):
            reorder_point_index(PRODUCTS, policy)

    def test_csv_writer_creates_output_directory_and_columns(self):
        rows = inventory_rows(
            PRODUCTS,
            WAREHOUSES,
            [{"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 4}],
        )
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested"
            write_inventory_csv(output, rows)
            self.assertTrue(output.is_dir())
            with (output / "inventory.csv").open(encoding="utf-8", newline="") as stream:
                reader = csv.DictReader(stream)
                self.assertEqual(
                    reader.fieldnames,
                    [
                        "sku",
                        "product_name",
                        "warehouse_id",
                        "warehouse_name",
                        "quantity_units",
                        "movement_count",
                        "unit_cost_cents",
                        "stock_value_cents",
                        "reorder_point_units",
                    ],
                )
                written = list(reader)
            self.assertEqual(len(written), 1)
            self.assertEqual(written[0]["sku"], "A")
            self.assertEqual(written[0]["quantity_units"], "4")
            self.assertEqual(written[0]["reorder_point_units"], "2")


if __name__ == "__main__":
    unittest.main()
