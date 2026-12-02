import json
import tempfile
import unittest
from pathlib import Path

from stock_report.cli import main
from stock_report.aggregate import inventory_rows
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


if __name__ == "__main__":
    unittest.main()
