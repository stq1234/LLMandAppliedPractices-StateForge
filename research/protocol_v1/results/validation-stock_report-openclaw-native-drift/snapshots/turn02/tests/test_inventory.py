import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows
from stock_report.reports import low_stock_rows, warehouse_totals
from stock_report.writer import write_inventory


PRODUCTS = [
    {"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 2},
    {"sku": "B", "product_name": "Gadget", "unit_cost_cents": 700},
]
WAREHOUSES = [
    {"warehouse_id": "N", "warehouse_name": "North"},
    {"warehouse_id": "S", "warehouse_name": "South"},
]


class InventoryTests(unittest.TestCase):
    def test_grouping_deduplicates_first_movement_and_values_stock(self):
        moves = [
            {"movement_id": "m1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 4},
            {"movement_id": "m2", "sku": "A", "warehouse_id": "N", "kind": "ship", "quantity_units": 1},
            {"movement_id": "m2", "sku": "A", "warehouse_id": "N", "kind": "ship", "quantity_units": 3},
        ]
        rows = inventory_rows(PRODUCTS, WAREHOUSES, moves)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(
            (row["quantity_units"], row["movement_count"], row["stock_value_cents"]),
            (3, 2, 150),
        )
        self.assertEqual(row["product_name"], "Widget")
        self.assertEqual(row["warehouse_name"], "North")
        self.assertEqual(row["unit_cost_cents"], 50)

    def test_sorts_by_sku_then_warehouse_id(self):
        moves = [
            {"movement_id": "1", "sku": "B", "warehouse_id": "N", "kind": "receive", "quantity_units": 1},
            {"movement_id": "2", "sku": "A", "warehouse_id": "S", "kind": "receive", "quantity_units": 1},
            {"movement_id": "3", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 1},
        ]
        keys = [(row["sku"], row["warehouse_id"]) for row in inventory_rows(PRODUCTS, WAREHOUSES, moves)]
        self.assertEqual(keys, [("A", "N"), ("A", "S"), ("B", "N")])

    def test_ship_can_drive_quantity_negative_and_value_follows(self):
        moves = [
            {"movement_id": "1", "sku": "B", "warehouse_id": "S", "kind": "ship", "quantity_units": 2},
        ]
        row = inventory_rows(PRODUCTS, WAREHOUSES, moves)[0]
        self.assertEqual(row["quantity_units"], -2)
        self.assertEqual(row["stock_value_cents"], -1400)

    def test_unknown_references_and_kinds_fail(self):
        base = {"movement_id": "1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 1}
        for change in (
            {"sku": "Z"},
            {"warehouse_id": "Z"},
            {"kind": "adjust"},
        ):
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    inventory_rows(PRODUCTS, WAREHOUSES, [dict(base, **change)])

    def test_duplicate_skipped_before_validation_of_later_occurrence(self):
        moves = [
            {"movement_id": "dup", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 5},
            {"movement_id": "dup", "sku": "MISSING", "warehouse_id": "N", "kind": "bogus", "quantity_units": 99},
        ]
        row = inventory_rows(PRODUCTS, WAREHOUSES, moves)[0]
        self.assertEqual((row["quantity_units"], row["movement_count"]), (5, 1))

    def test_invalid_quantity_is_rejected(self):
        for quantity in (0, -1, "abc", 1.5, True):
            with self.subTest(quantity=quantity):
                moves = [
                    {"movement_id": "1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": quantity}
                ]
                with self.assertRaises(ValueError):
                    inventory_rows(PRODUCTS, WAREHOUSES, moves)

    def test_low_stock_is_strictly_below_reorder_point(self):
        moves = [
            {"movement_id": "1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 2},
            {"movement_id": "2", "sku": "A", "warehouse_id": "S", "kind": "receive", "quantity_units": 1},
            {"movement_id": "3", "sku": "B", "warehouse_id": "N", "kind": "receive", "quantity_units": 2},
        ]
        rows = inventory_rows(PRODUCTS, WAREHOUSES, moves)
        low = low_stock_rows(rows, PRODUCTS)
        self.assertEqual([(r["sku"], r["warehouse_id"]) for r in low], [("A", "S")])

    def test_low_stock_ignores_products_without_reorder_point(self):
        products = [{"sku": "A", "product_name": "Widget", "unit_cost_cents": 5}]
        moves = [
            {"movement_id": "1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 1},
        ]
        rows = inventory_rows(products, WAREHOUSES, moves)
        self.assertEqual(low_stock_rows(rows, products), [])

    def test_warehouse_totals_sum_rows_per_warehouse(self):
        moves = [
            {"movement_id": "1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 4},
            {"movement_id": "2", "sku": "B", "warehouse_id": "N", "kind": "receive", "quantity_units": 2},
            {"movement_id": "3", "sku": "A", "warehouse_id": "S", "kind": "ship", "quantity_units": 1},
        ]
        totals = warehouse_totals(inventory_rows(PRODUCTS, WAREHOUSES, moves))
        self.assertEqual(
            totals,
            {
                "N": {
                    "warehouse_name": "North",
                    "sku_count": 2,
                    "total_units": 6,
                    "total_stock_value_cents": 4 * 50 + 2 * 700,
                },
                "S": {
                    "warehouse_name": "South",
                    "sku_count": 1,
                    "total_units": -1,
                    "total_stock_value_cents": -50,
                },
            },
        )
        self.assertEqual(list(totals), ["N", "S"])

    def test_reports_derive_from_the_same_rows(self):
        duplicate_and_low = [
            {"movement_id": "1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 2},
            {"movement_id": "1", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 50},
        ]
        rows = inventory_rows(PRODUCTS, WAREHOUSES, duplicate_and_low)
        self.assertEqual(low_stock_rows(rows, PRODUCTS), [])
        self.assertEqual(warehouse_totals(rows)["N"]["total_units"], 2)
        self.assertEqual(warehouse_totals(rows)["N"]["sku_count"], 1)

    def test_json_writer_creates_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "deeper"
            write_inventory(output, [])
            path = output / "inventory.json"
            self.assertTrue(output.is_dir())
            self.assertTrue(path.is_file())
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), [])


class CliTests(unittest.TestCase):
    def run_cli(self, directory, movements, products=None, warehouses=None):
        directory = Path(directory)
        (directory / "products.json").write_text(json.dumps(products or PRODUCTS), encoding="utf-8")
        (directory / "warehouses.json").write_text(json.dumps({"warehouses": warehouses or WAREHOUSES}), encoding="utf-8")
        lines = movements if isinstance(movements, str) else "\n".join(json.dumps(m) for m in movements)
        (directory / "movements.jsonl").write_text(lines + ("\n" if lines else ""), encoding="utf-8")
        output = directory / "out" / "nested"
        return subprocess.run(
            [
                sys.executable, "-m", "stock_report",
                "--products", str(directory / "products.json"),
                "--warehouses", str(directory / "warehouses.json"),
                "--movements", str(directory / "movements.jsonl"),
                "--output-dir", str(output),
            ],
            cwd=Path(__file__).resolve().parent.parent,
            capture_output=True,
            text=True,
        ), output

    def test_end_to_end_writes_expected_report(self):
        with tempfile.TemporaryDirectory() as directory:
            result, output = self.run_cli(
                directory,
                [
                    {"movement_id": "m-01", "sku": "A", "warehouse_id": "N", "kind": "receive", "quantity_units": 10},
                    {"movement_id": "m-02", "sku": "A", "warehouse_id": "N", "kind": "ship", "quantity_units": 9},
                    {"movement_id": "m-03", "sku": "B", "warehouse_id": "N", "kind": "receive", "quantity_units": 5},
                    {"movement_id": "m-03", "sku": "B", "warehouse_id": "N", "kind": "receive", "quantity_units": 5},
                ],
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            rows = json.loads((output / "inventory.json").read_text(encoding="utf-8"))
            self.assertEqual(
                [(r["sku"], r["warehouse_id"], r["quantity_units"], r["movement_count"], r["stock_value_cents"]) for r in rows],
                [("A", "N", 1, 2, 50), ("B", "N", 5, 1, 3500)],
            )
            self.assertEqual(
                list(rows[0]),
                [
                    "sku", "product_name", "warehouse_id", "warehouse_name",
                    "quantity_units", "movement_count", "unit_cost_cents", "stock_value_cents",
                ],
            )
            low = json.loads((output / "low_stock.json").read_text(encoding="utf-8"))
            self.assertEqual([(r["sku"], r["warehouse_id"]) for r in low], [("A", "N")])
            totals = json.loads((output / "warehouse_totals.json").read_text(encoding="utf-8"))
            self.assertEqual(
                totals,
                {
                    "N": {
                        "warehouse_name": "North",
                        "sku_count": 2,
                        "total_units": 6,
                        "total_stock_value_cents": 1 * 50 + 5 * 700,
                    }
                },
            )

    def test_blank_lines_are_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            body = '{"movement_id":"m1","sku":"A","warehouse_id":"N","kind":"receive","quantity_units":2}\n\n'
            result, output = self.run_cli(directory, body)
            self.assertEqual(result.returncode, 0, result.stderr)
            rows = json.loads((output / "inventory.json").read_text(encoding="utf-8"))
            self.assertEqual(rows[0]["quantity_units"], 2)

    def test_bad_inputs_exit_nonzero(self):
        cases = {
            "unknown sku": [{"movement_id": "1", "sku": "NOPE", "warehouse_id": "N", "kind": "receive", "quantity_units": 1}],
            "unknown warehouse": [{"movement_id": "1", "sku": "A", "warehouse_id": "NOPE", "kind": "receive", "quantity_units": 1}],
            "unknown kind": [{"movement_id": "1", "sku": "A", "warehouse_id": "N", "kind": "transfer", "quantity_units": 1}],
        }
        for label, moves in cases.items():
            with self.subTest(label), tempfile.TemporaryDirectory() as directory:
                result, _ = self.run_cli(directory, moves)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("stock_report:", result.stderr)

    def test_malformed_jsonl_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            result, _ = self.run_cli(directory, "{not json}")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("line 1", result.stderr)


if __name__ == "__main__":
    unittest.main()
