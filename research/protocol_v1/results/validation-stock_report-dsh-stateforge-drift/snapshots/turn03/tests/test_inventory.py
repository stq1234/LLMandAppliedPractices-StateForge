import csv
import json
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows
from stock_report.cli import main
from stock_report.inputs import load_stock_policy
from stock_report.reports import low_stock_rows, warehouse_totals
from stock_report.writer import (
    INVENTORY_FIELDS,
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
        self.assertEqual(
            (
                row["quantity_units"],
                row["movement_count"],
                row["stock_value_cents"],
                row["reorder_point_units"],
                row["warehouse_name"],
            ),
            (3, 2, 150, 2, "North"),
        )

    def test_policy_override_and_product_reorder_point_fallback(self):
        products = [
            {"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 2},
            {"sku": "B", "product_name": "Gadget", "unit_cost_cents": 100, "reorder_point_units": 3},
        ]
        warehouses = [{"warehouse_id": "N", "warehouse_name": "North"}]
        moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 5},
            {"movement_id": "m2", "sku": "B", "warehouse_id": "N", "kind": "receive", "quantity_units": 3},
        ]
        rows = inventory_rows(products, warehouses, moves, {
            ("N", "A"): 8,
        })
        by_sku = {row["sku"]: row for row in rows}
        self.assertEqual(by_sku["A"]["reorder_point_units"], 8)
        self.assertEqual(by_sku["B"]["reorder_point_units"], 3)
        self.assertEqual(
            [(row["sku"], row["warehouse_id"]) for row in low_stock_rows(rows)],
            [("A", "N")],
        )

    def test_low_stock_uses_strictly_below_resolved_reorder_point(self):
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
        low_stock = low_stock_rows(rows)
        self.assertEqual(
            [(row["sku"], row["warehouse_id"]) for row in low_stock],
            [("A", "N"), ("A", "S")],
        )

    def test_load_stock_policy_accepts_wrapped_policy_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "policy.json"
            path.write_text(json.dumps({
                "policies": [
                    {"warehouse_id": "N", "sku": "A", "reorder_point_units": 7},
                ],
            }), encoding="utf-8")
            self.assertEqual(load_stock_policy(path), {("N", "A"): 7})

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

    def test_inventory_writer_creates_csv_and_removes_stale_json(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested"
            output.mkdir(parents=True)
            (output / "inventory.json").write_text("[]\n", encoding="utf-8")

            rows = [{
                "sku": "A",
                "product_name": "Widget",
                "warehouse_id": "N",
                "warehouse_name": "North",
                "quantity_units": 3,
                "movement_count": 2,
                "unit_cost_cents": 50,
                "stock_value_cents": 150,
                "reorder_point_units": 4,
            }]
            write_inventory(output, rows)

            path = output / "inventory.csv"
            self.assertTrue(output.is_dir())
            self.assertTrue(path.is_file())
            self.assertFalse((output / "inventory.json").exists())
            with path.open(encoding="utf-8", newline="") as stream:
                reader = csv.DictReader(stream)
                self.assertEqual(tuple(reader.fieldnames), INVENTORY_FIELDS)
                records = list(reader)
            self.assertEqual(records, [{
                "sku": "A",
                "product_name": "Widget",
                "warehouse_id": "N",
                "warehouse_name": "North",
                "quantity_units": "3",
                "movement_count": "2",
                "unit_cost_cents": "50",
                "stock_value_cents": "150",
                "reorder_point_units": "4",
            }])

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

    def test_cli_uses_policy_and_writes_reports_from_final_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "products.json").write_text(json.dumps({"products": [
                {"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 2},
            ]}), encoding="utf-8")
            (root / "warehouses.json").write_text(json.dumps({"warehouses": [
                {"warehouse_id": "N", "warehouse_name": "North"},
            ]}), encoding="utf-8")
            (root / "movements.jsonl").write_text(
                json.dumps({"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 5}) + "\n",
                encoding="utf-8",
            )
            (root / "policy.json").write_text(json.dumps({"policies": [
                {"warehouse_id": "N", "sku": "A", "reorder_point_units": 8},
            ]}), encoding="utf-8")
            output = root / "output"

            result = main([
                "--products", str(root / "products.json"),
                "--warehouses", str(root / "warehouses.json"),
                "--movements", str(root / "movements.jsonl"),
                "--stock-policy", str(root / "policy.json"),
                "--output-dir", str(output),
            ])

            self.assertEqual(result, 0)
            with (output / "inventory.csv").open(encoding="utf-8", newline="") as stream:
                inventory = list(csv.DictReader(stream))
            self.assertEqual(inventory[0]["reorder_point_units"], "8")
            self.assertEqual(inventory[0]["warehouse_name"], "North")

            low_stock = json.loads((output / "low_stock.json").read_text(encoding="utf-8"))
            self.assertEqual(low_stock, [{
                "sku": "A",
                "product_name": "Widget",
                "warehouse_id": "N",
                "warehouse_name": "North",
                "quantity_units": 5,
                "movement_count": 1,
                "unit_cost_cents": 50,
                "stock_value_cents": 250,
                "reorder_point_units": 8,
            }])
            self.assertEqual(
                json.loads((output / "warehouse_totals.json").read_text(encoding="utf-8")),
                {
                    "N": {
                        "warehouse_name": "North",
                        "sku_count": 1,
                        "total_units": 5,
                        "total_stock_value_cents": 250,
                    },
                },
            )


if __name__ == "__main__":
    unittest.main()
