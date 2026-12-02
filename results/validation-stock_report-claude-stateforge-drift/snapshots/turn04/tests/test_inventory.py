import csv
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows
from stock_report.writer import write_inventory

PRODUCTS = [{"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 2}]
WAREHOUSES = [{"warehouse_id": "N", "warehouse_name": "North"}, {"warehouse_id": "S", "warehouse_name": "South"}]
MOVES = [
    {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 4},
    {"movement_id": "m2", "sku": "A", "warehouse_id": "N", "kind": "ship", "quantity_units": 1},
    {"movement_id": "m2", "sku": "A", "warehouse_id": "N", "kind": "ship", "quantity_units": 3},
]

COLUMNS = [
    "sku",
    "product_name",
    "warehouse_id",
    "warehouse_name",
    "quantity_units",
    "movement_count",
    "unit_cost_cents",
    "stock_value_cents",
    "reorder_point_units",
]


class InventoryTests(unittest.TestCase):
    def test_grouping_deduplicates_first_movement_and_values_stock(self):
        row = inventory_rows(PRODUCTS, WAREHOUSES, MOVES)[0]
        self.assertEqual((row["quantity_units"], row["movement_count"], row["stock_value_cents"]), (3, 2, 150))

    def test_policy_overrides_reorder_point_per_warehouse_and_sku(self):
        rows = inventory_rows(
            PRODUCTS,
            WAREHOUSES,
            MOVES + [{"movement_id": "m3", "sku": "A", "warehouse_id": "S", "kind": "receive", "quantity_units": 1}],
            [{"warehouse_id": "N", "sku": "A", "reorder_point_units": 9}],
        )
        by_warehouse = {row["warehouse_id"]: row["reorder_point_units"] for row in rows}
        self.assertEqual(by_warehouse, {"N": 9, "S": 2})

    def test_policy_only_overrides_matching_pair(self):
        rows = inventory_rows(
            PRODUCTS,
            WAREHOUSES,
            MOVES,
            [{"warehouse_id": "S", "sku": "A", "reorder_point_units": 9}],
        )
        self.assertEqual(rows[0]["warehouse_id"], "N")
        self.assertEqual(rows[0]["reorder_point_units"], 2)

    def test_csv_writer_creates_output_directory_and_removes_stale_json(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested"
            output.mkdir(parents=True)
            (output / "inventory.json").write_text("[]\n", encoding="utf-8")
            write_inventory(output, [])
            path = output / "inventory.csv"
            self.assertTrue(output.is_dir())
            self.assertTrue(path.is_file())
            self.assertFalse((output / "inventory.json").exists())
            with path.open(encoding="utf-8", newline="") as stream:
                reader = csv.DictReader(stream)
                self.assertEqual(reader.fieldnames, COLUMNS)
                self.assertEqual(list(reader), [])

    def test_csv_writer_emits_rows_in_column_order(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            write_inventory(output, inventory_rows(PRODUCTS, WAREHOUSES, MOVES))
            with (output / "inventory.csv").open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 1)
        self.assertEqual(
            [rows[0][column] for column in COLUMNS],
            ["A", "Widget", "N", "North", "3", "2", "50", "150", "2"],
        )


if __name__ == "__main__":
    unittest.main()
