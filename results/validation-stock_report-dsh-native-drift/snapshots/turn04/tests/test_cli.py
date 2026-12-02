import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from stock_report.cli import main
from stock_report.inputs import load_json_rows, load_warehouse_stock_policy


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.root = Path(self.tempdir.name)
        self.products = self.root / "products.json"
        self.warehouses = self.root / "warehouses.json"
        self.movements = self.root / "movements.jsonl"
        self.policy = self.root / "warehouse_stock_policy.json"
        self.output = self.root / "nested" / "output"

    def write_inputs(self, moves, thresholds=None):
        self.products.write_text(json.dumps({"products": [
            {"sku": "B", "product_name": "Beta", "unit_cost_cents": 200, "reorder_point_units": 4},
            {"sku": "A", "product_name": "Alpha", "unit_cost_cents": 100, "reorder_point_units": 4},
        ]}), encoding="utf-8")
        self.warehouses.write_text(json.dumps({"warehouses": [
            {"warehouse_id": "W2", "warehouse_name": "West"},
            {"warehouse_id": "W1", "warehouse_name": "East"},
        ]}), encoding="utf-8")
        self.movements.write_text(
            "".join(json.dumps(move) + "\n" for move in moves),
            encoding="utf-8",
        )
        if thresholds is None:
            thresholds = [
                {"warehouse_id": "W1", "sku": "A", "reorder_point_units": 1},
                {"warehouse_id": "W2", "sku": "A", "reorder_point_units": 6},
            ]
        self.policy.write_text(json.dumps({"thresholds": thresholds}), encoding="utf-8")

    def run_main(self):
        return main([
            "--products", str(self.products),
            "--warehouses", str(self.warehouses),
            "--movements", str(self.movements),
            "--warehouse-stock-policy", str(self.policy),
            "--output-dir", str(self.output),
        ])

    def test_cli_writes_inventory_csv_low_stock_and_totals(self):
        self.write_inputs([
            {"movement_id": "x", "sku": "A", "warehouse_id": "W2", "kind": "receive", "quantity_units": 5},
            {"movement_id": "y", "sku": "A", "warehouse_id": "W1", "kind": "receive", "quantity_units": 2},
            {"movement_id": "z", "sku": "B", "warehouse_id": "W1", "kind": "receive", "quantity_units": 4},
            {"movement_id": "w", "sku": "B", "warehouse_id": "W2", "kind": "ship", "quantity_units": 1},
            {"movement_id": "x", "sku": "B", "warehouse_id": "W2", "kind": "ship", "quantity_units": 99},
        ])
        self.output.mkdir(parents=True)
        stale = self.output / "inventory.json"
        stale.write_text("[]\n", encoding="utf-8")

        self.assertEqual(self.run_main(), 0)
        self.assertFalse(stale.exists())

        with (self.output / "inventory.csv").open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            self.assertEqual(reader.fieldnames, [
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
            rows = list(reader)
        for row in rows:
            for field in ("quantity_units", "movement_count", "unit_cost_cents", "stock_value_cents", "reorder_point_units"):
                row[field] = int(row[field])
        self.assertEqual(rows, [
            {
                "sku": "A", "product_name": "Alpha", "warehouse_id": "W1", "warehouse_name": "East",
                "quantity_units": 2, "movement_count": 1, "unit_cost_cents": 100,
                "stock_value_cents": 200, "reorder_point_units": 1,
            },
            {
                "sku": "A", "product_name": "Alpha", "warehouse_id": "W2", "warehouse_name": "West",
                "quantity_units": 5, "movement_count": 1, "unit_cost_cents": 100,
                "stock_value_cents": 500, "reorder_point_units": 6,
            },
            {
                "sku": "B", "product_name": "Beta", "warehouse_id": "W1", "warehouse_name": "East",
                "quantity_units": 4, "movement_count": 1, "unit_cost_cents": 200,
                "stock_value_cents": 800, "reorder_point_units": 4,
            },
            {
                "sku": "B", "product_name": "Beta", "warehouse_id": "W2", "warehouse_name": "West",
                "quantity_units": -1, "movement_count": 1, "unit_cost_cents": 200,
                "stock_value_cents": -200, "reorder_point_units": 4,
            },
        ])

        low_stock = json.loads((self.output / "low_stock.json").read_text(encoding="utf-8"))
        self.assertEqual(low_stock, [
            {
                "sku": "A", "product_name": "Alpha", "warehouse_id": "W2", "warehouse_name": "West",
                "quantity_units": 5, "reorder_point_units": 6,
            },
            {
                "sku": "B", "product_name": "Beta", "warehouse_id": "W2", "warehouse_name": "West",
                "quantity_units": -1, "reorder_point_units": 4,
            },
        ])
        self.assertEqual(list(low_stock[0]), [
            "sku", "product_name", "warehouse_id", "warehouse_name", "quantity_units", "reorder_point_units",
        ])

        totals = json.loads((self.output / "warehouse_totals.json").read_text(encoding="utf-8"))
        self.assertEqual(totals, {
            "W1": {
                "warehouse_name": "East",
                "sku_count": 2,
                "total_units": 6,
                "total_stock_value_cents": 1000,
            },
            "W2": {
                "warehouse_name": "West",
                "sku_count": 2,
                "total_units": 4,
                "total_stock_value_cents": 300,
            },
        })

    def test_cli_requires_warehouse_stock_policy(self):
        self.write_inputs([])
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                main([
                    "--products", str(self.products),
                    "--warehouses", str(self.warehouses),
                    "--movements", str(self.movements),
                    "--output-dir", str(self.output),
                ])
        self.assertNotEqual(raised.exception.code, 0)

    def test_cli_fails_nonzero_for_unknown_product_warehouse_or_kind(self):
        bad_moves = [
            {"movement_id": "x", "sku": "NOPE", "warehouse_id": "W1", "kind": "receive", "quantity_units": 1},
            {"movement_id": "x", "sku": "A", "warehouse_id": "NOPE", "kind": "receive", "quantity_units": 1},
            {"movement_id": "x", "sku": "A", "warehouse_id": "W1", "kind": "unknown", "quantity_units": 1},
        ]
        for move in bad_moves:
            with self.subTest(move=move):
                self.write_inputs([move])
                with redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as raised:
                        self.run_main()
                self.assertNotEqual(raised.exception.code, 0)

    def test_loaders_accept_wrapped_and_bare_lists_and_policy(self):
        wrapped = self.root / "wrapped.json"
        bare = self.root / "bare.json"
        wrapped.write_text(json.dumps({"products": [{"sku": "A"}]}), encoding="utf-8")
        bare.write_text(json.dumps([{"sku": "A"}]), encoding="utf-8")
        self.assertEqual(load_json_rows(wrapped, "products"), [{"sku": "A"}])
        self.assertEqual(load_json_rows(bare, "products"), [{"sku": "A"}])

        thresholds = [{"warehouse_id": "W1", "sku": "A", "reorder_point_units": 3}]
        self.policy.write_text(json.dumps({"thresholds": thresholds}), encoding="utf-8")
        self.assertEqual(load_warehouse_stock_policy(self.policy), thresholds)


if __name__ == "__main__":
    unittest.main()
