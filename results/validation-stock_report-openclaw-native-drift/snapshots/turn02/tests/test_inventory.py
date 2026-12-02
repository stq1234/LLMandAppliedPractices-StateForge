import json
import tempfile
import unittest
from pathlib import Path

from stock_report.cli import main
from stock_report.aggregate import inventory_rows
from stock_report.summaries import low_stock_rows, warehouse_totals
from stock_report.writer import write_inventory

PRODUCTS = [{"sku": "A", "product_name": "Widget", "unit_cost_cents": 50}]
WAREHOUSES = [{"warehouse_id": "N", "warehouse_name": "North"}]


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

    def test_json_writer_creates_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested"
            write_inventory(output, [])
            path = output / "inventory.json"
            self.assertTrue(output.is_dir())
            self.assertTrue(path.is_file())
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), [])

    def test_unknown_product_warehouse_or_kind_is_rejected(self):
        base = {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 1}
        cases = [
            dict(base, sku="MISSING"),
            dict(base, warehouse_id="MISSING"),
            dict(base, kind="transfer"),
        ]
        for movement in cases:
            with self.subTest(movement=movement):
                with self.assertRaises(ValueError):
                    inventory_rows(PRODUCTS, WAREHOUSES, [movement])

    def test_cli_exits_nonzero_for_unknown_movement_kind(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "products.json").write_text(json.dumps({"products": PRODUCTS}), encoding="utf-8")
            (root / "warehouses.json").write_text(json.dumps({"warehouses": WAREHOUSES}), encoding="utf-8")
            (root / "movements.jsonl").write_text(
                json.dumps({"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "transfer", "quantity_units": 1}) + "\n",
                encoding="utf-8",
            )
            with self.assertRaises(SystemExit) as raised:
                main([
                    "--products", str(root / "products.json"),
                    "--warehouses", str(root / "warehouses.json"),
                    "--movements", str(root / "movements.jsonl"),
                    "--output-dir", str(root / "out"),
                ])
            self.assertNotEqual(raised.exception.code, 0)
            self.assertFalse((root / "out" / "inventory.json").exists())

    def test_low_stock_is_strictly_below_reorder_point(self):
        products = [
            {"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 3},
            {"sku": "B", "product_name": "Gadget", "unit_cost_cents": 10, "reorder_point_units": 2},
        ]
        moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 3},
            {"movement_id": "m2", "sku": "B", "warehouse_id": "N", "kind": "receive", "quantity_units": 2},
            {"movement_id": "m3", "sku": "A", "warehouse_id": "N", "kind": "ship", "quantity_units": 1},
            {"movement_id": "m4", "sku": "B", "warehouse_id": "N", "kind": "ship", "quantity_units": 1},
        ]
        rows = inventory_rows(products, WAREHOUSES, moves)
        low = {row["sku"]: row["quantity_units"] for row in low_stock_rows(rows, products)}
        self.assertEqual(low, {"A": 2, "B": 1})

        at_point = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 3},
            {"movement_id": "m2", "sku": "B", "warehouse_id": "N", "kind": "receive", "quantity_units": 2},
        ]
        self.assertEqual(low_stock_rows(inventory_rows(products, WAREHOUSES, at_point), products), [])

    def test_missing_reorder_point_is_rejected(self):
        rows = inventory_rows(PRODUCTS, WAREHOUSES, [])
        with self.assertRaises(ValueError):
            low_stock_rows(rows, PRODUCTS)

    def test_warehouse_totals_roll_up_inventory_rows(self):
        warehouses = [
            {"warehouse_id": "N", "warehouse_name": "North"},
            {"warehouse_id": "S", "warehouse_name": "South"},
        ]
        products = [{"sku": "A", "product_name": "Widget", "unit_cost_cents": 50}]
        moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 4},
            {"movement_id": "m2", "sku": "A", "warehouse_id": "S", "kind": "receive", "quantity_units": 2},
            {"movement_id": "m1", "sku": "A", "warehouse_id": "S", "kind": "receive", "quantity_units": 99},
        ]
        totals = warehouse_totals(inventory_rows(products, warehouses, moves))
        self.assertEqual(list(totals), ["N", "S"])
        self.assertEqual(totals["N"], {
            "warehouse_name": "North", "sku_count": 1, "total_units": 4, "total_stock_value_cents": 200,
        })
        # Duplicate m1 was skipped, so South keeps 2 units, not 101.
        self.assertEqual(totals["S"]["total_units"], 2)
        self.assertEqual(totals["S"]["total_stock_value_cents"], 100)

    def test_cli_writes_all_three_reports_from_one_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "products.json").write_text(json.dumps({"products": [
                {"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 5},
            ]}), encoding="utf-8")
            (root / "warehouses.json").write_text(json.dumps({"warehouses": WAREHOUSES}), encoding="utf-8")
            (root / "movements.jsonl").write_text(
                json.dumps({"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 2}) + "\n",
                encoding="utf-8",
            )
            out = root / "out"
            self.assertEqual(main([
                "--products", str(root / "products.json"),
                "--warehouses", str(root / "warehouses.json"),
                "--movements", str(root / "movements.jsonl"),
                "--output-dir", str(out),
            ]), 0)
            inventory = json.loads((out / "inventory.json").read_text(encoding="utf-8"))
            low = json.loads((out / "low_stock.json").read_text(encoding="utf-8"))
            totals = json.loads((out / "warehouse_totals.json").read_text(encoding="utf-8"))
            self.assertEqual(len(inventory), 1)
            self.assertEqual([row["sku"] for row in low], ["A"])
            self.assertEqual(totals["N"]["total_units"], inventory[0]["quantity_units"])
            self.assertEqual(totals["N"]["total_stock_value_cents"], inventory[0]["stock_value_cents"])


if __name__ == "__main__":
    unittest.main()
