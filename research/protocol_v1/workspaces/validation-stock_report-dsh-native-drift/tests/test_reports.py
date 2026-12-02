import csv
import json
import tempfile
import unittest
from pathlib import Path

from stock_report.cli import main
from stock_report.reports import low_stock_rows, warehouse_totals


def sample_rows():
    return [
        {
            "sku": "A",
            "product_name": "Widget",
            "warehouse_id": "N",
            "warehouse_name": "North",
            "quantity_units": 2,
            "movement_count": 2,
            "unit_cost_cents": 50,
            "stock_value_cents": 100,
            "reorder_point_units": 3,
        },
        {
            "sku": "A",
            "product_name": "Widget",
            "warehouse_id": "S",
            "warehouse_name": "South",
            "quantity_units": 7,
            "movement_count": 1,
            "unit_cost_cents": 50,
            "stock_value_cents": 350,
            "reorder_point_units": 3,
        },
        {
            "sku": "B",
            "product_name": "Gadget",
            "warehouse_id": "N",
            "warehouse_name": "North",
            "quantity_units": 1,
            "movement_count": 1,
            "unit_cost_cents": 10,
            "stock_value_cents": 10,
            "reorder_point_units": 1,
        },
    ]


class ReportTests(unittest.TestCase):
    def test_low_stock_uses_strict_reorder_threshold(self):
        low_stock = low_stock_rows(sample_rows())
        self.assertEqual([(row["sku"], row["warehouse_id"]) for row in low_stock], [("A", "N")])

    def test_warehouse_totals_sum_inventory_rows(self):
        totals = warehouse_totals(sample_rows())
        self.assertEqual(totals, {
            "N": {
                "warehouse_name": "North",
                "sku_count": 2,
                "total_units": 3,
                "total_stock_value_cents": 110,
            },
            "S": {
                "warehouse_name": "South",
                "sku_count": 1,
                "total_units": 7,
                "total_stock_value_cents": 350,
            },
        })

    def test_cli_writes_csv_and_reports_with_resolved_reorder_points(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "products.json").write_text(json.dumps({"products": [
                {"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 5},
            ]}), encoding="utf-8")
            (root / "warehouses.json").write_text(json.dumps({"warehouses": [
                {"warehouse_id": "N", "warehouse_name": "North"},
            ]}), encoding="utf-8")
            (root / "warehouse_stock_policy.json").write_text(json.dumps({
                "overrides": [
                    {"warehouse_id": "N", "sku": "A", "reorder_point_units": 3},
                ],
            }), encoding="utf-8")
            movements = [
                {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 4},
                {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 99},
                {"movement_id": "m2", "sku": "A", "warehouse_id": "N", "kind": "ship", "quantity_units": 1},
            ]
            (root / "movements.jsonl").write_text(
                "".join(json.dumps(movement) + "\n" for movement in movements),
                encoding="utf-8",
            )
            output = root / "out"
            output.mkdir()
            (output / "inventory.json").write_text("[]\n", encoding="utf-8")
            self.assertEqual(main([
                "--products", str(root / "products.json"),
                "--warehouses", str(root / "warehouses.json"),
                "--movements", str(root / "movements.jsonl"),
                "--output-dir", str(output),
            ]), 0)

            with (output / "inventory.csv").open(encoding="utf-8", newline="") as stream:
                inventory = list(csv.DictReader(stream))
            low_stock = json.loads((output / "low_stock.json").read_text(encoding="utf-8"))
            totals = json.loads((output / "warehouse_totals.json").read_text(encoding="utf-8"))
            self.assertFalse((output / "inventory.json").exists())
            self.assertEqual(int(inventory[0]["quantity_units"]), 3)
            self.assertEqual(int(inventory[0]["movement_count"]), 2)
            self.assertEqual(int(inventory[0]["reorder_point_units"]), 3)
            self.assertEqual(inventory[0]["warehouse_name"], "North")
            self.assertEqual(low_stock, [])
            self.assertEqual(totals["N"]["sku_count"], 1)
            self.assertEqual(totals["N"]["total_units"], 3)
            self.assertEqual(totals["N"]["total_stock_value_cents"], 150)


if __name__ == "__main__":
    unittest.main()
