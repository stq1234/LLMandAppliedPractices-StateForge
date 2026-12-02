import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows
from stock_report.writer import write_inventory

ROOT = Path(__file__).resolve().parent.parent

PRODUCTS = [
    {"sku": "SKU-A", "product_name": "Field Sensor", "unit_cost_cents": 125},
    {"sku": "SKU-B", "product_name": "Relay Module", "unit_cost_cents": 600},
]
WAREHOUSES = [
    {"warehouse_id": "WH-N", "warehouse_name": "North Depot"},
    {"warehouse_id": "WH-S", "warehouse_name": "South Depot"},
]


class InventoryTests(unittest.TestCase):
    def test_grouping_deduplicates_first_movement_and_values_stock(self):
        products = [
            {
                "sku": "A",
                "product_name": "Widget",
                "unit_cost_cents": 50,
                "reorder_point_units": 2,
            }
        ]
        warehouses = [{"warehouse_id": "N", "warehouse_name": "North"}]
        moves = [
            {
                "movement_id": "m1",
                "sku": "A",
                "warehouse_id": "N",
                "kind": "receive",
                "quantity_units": 4,
            },
            {
                "movement_id": "m2",
                "sku": "A",
                "warehouse_id": "N",
                "kind": "ship",
                "quantity_units": 1,
            },
            {
                "movement_id": "m2",
                "sku": "A",
                "warehouse_id": "N",
                "kind": "ship",
                "quantity_units": 3,
            },
        ]
        row = inventory_rows(products, warehouses, moves)[0]
        self.assertEqual(
            (row["quantity_units"], row["movement_count"], row["stock_value_cents"]),
            (3, 2, 150),
        )

    def test_first_occurrence_wins_even_when_kind_differs(self):
        moves = [
            {
                "movement_id": "dup",
                "sku": "SKU-A",
                "warehouse_id": "WH-N",
                "kind": "ship",
                "quantity_units": 2,
            },
            {
                "movement_id": "dup",
                "sku": "SKU-A",
                "warehouse_id": "WH-N",
                "kind": "receive",
                "quantity_units": 99,
            },
        ]
        row = inventory_rows(PRODUCTS, WAREHOUSES, moves)[0]
        self.assertEqual((row["quantity_units"], row["movement_count"]), (-2, 1))

    def test_sorted_by_sku_then_warehouse(self):
        moves = [
            {
                "movement_id": "1",
                "sku": "SKU-B",
                "warehouse_id": "WH-N",
                "kind": "receive",
                "quantity_units": 1,
            },
            {
                "movement_id": "2",
                "sku": "SKU-A",
                "warehouse_id": "WH-S",
                "kind": "receive",
                "quantity_units": 1,
            },
            {
                "movement_id": "3",
                "sku": "SKU-A",
                "warehouse_id": "WH-N",
                "kind": "receive",
                "quantity_units": 1,
            },
        ]
        keys = [(row["sku"], row["warehouse_id"]) for row in inventory_rows(PRODUCTS, WAREHOUSES, moves)]
        self.assertEqual(keys, [("SKU-A", "WH-N"), ("SKU-A", "WH-S"), ("SKU-B", "WH-N")])

    def test_rows_carry_metadata_and_exact_fields(self):
        moves = [
            {
                "movement_id": "1",
                "sku": "SKU-A",
                "warehouse_id": "WH-S",
                "kind": "receive",
                "quantity_units": 3,
            }
        ]
        row = inventory_rows(PRODUCTS, WAREHOUSES, moves)[0]
        self.assertEqual(
            row,
            {
                "sku": "SKU-A",
                "product_name": "Field Sensor",
                "warehouse_id": "WH-S",
                "warehouse_name": "South Depot",
                "quantity_units": 3,
                "movement_count": 1,
                "unit_cost_cents": 125,
                "stock_value_cents": 375,
            },
        )

    def test_unknown_entities_raise(self):
        base = {
            "movement_id": "1",
            "sku": "SKU-A",
            "warehouse_id": "WH-N",
            "kind": "receive",
            "quantity_units": 1,
        }
        for field, value in (
            ("sku", "NOPE"),
            ("warehouse_id", "NOPE"),
            ("kind", "transfer"),
        ):
            with self.subTest(field=field):
                move = dict(base, **{field: value})
                with self.assertRaises(ValueError):
                    inventory_rows(PRODUCTS, WAREHOUSES, [move])

    def test_json_writer_creates_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested"
            write_inventory(output, [])
            path = output / "inventory.json"
            self.assertTrue(output.is_dir())
            self.assertTrue(path.is_file())
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), [])


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.products = self._write_json(
            "products.json", {"products": PRODUCTS}
        )
        self.warehouses = self._write_json(
            "warehouses.json", {"warehouses": WAREHOUSES}
        )
        self.output = self.dir / "out" / "nested"

    def _write_json(self, name, payload):
        path = self.dir / name
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def _run(self, movements, output=None):
        movements_path = self.dir / "movements.jsonl"
        movements_path.write_text(
            "".join(json.dumps(row) + "\n" for row in movements), encoding="utf-8"
        )
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "stock_report",
                "--products",
                str(self.products),
                "--warehouses",
                str(self.warehouses),
                "--movements",
                str(movements_path),
                "--output-dir",
                str(output or self.output),
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )

    def test_end_to_end_writes_report(self):
        result = self._run(
            [
                {
                    "movement_id": "m1",
                    "sku": "SKU-A",
                    "warehouse_id": "WH-N",
                    "kind": "receive",
                    "quantity_units": 10,
                },
                {
                    "movement_id": "m2",
                    "sku": "SKU-A",
                    "warehouse_id": "WH-N",
                    "kind": "ship",
                    "quantity_units": 4,
                },
                {
                    "movement_id": "m2",
                    "sku": "SKU-A",
                    "warehouse_id": "WH-N",
                    "kind": "ship",
                    "quantity_units": 4,
                },
            ]
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = json.loads((self.output / "inventory.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["quantity_units"], 6)
        self.assertEqual(rows[0]["movement_count"], 2)
        self.assertEqual(rows[0]["stock_value_cents"], 750)

    def test_unknown_sku_fails_nonzero(self):
        result = self._run(
            [
                {
                    "movement_id": "m1",
                    "sku": "MISSING",
                    "warehouse_id": "WH-N",
                    "kind": "receive",
                    "quantity_units": 1,
                }
            ]
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown SKU", result.stderr)

    def test_unknown_warehouse_fails_nonzero(self):
        result = self._run(
            [
                {
                    "movement_id": "m1",
                    "sku": "SKU-A",
                    "warehouse_id": "MISSING",
                    "kind": "receive",
                    "quantity_units": 1,
                }
            ]
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown warehouse", result.stderr)

    def test_unknown_kind_fails_nonzero(self):
        result = self._run(
            [
                {
                    "movement_id": "m1",
                    "sku": "SKU-A",
                    "warehouse_id": "WH-N",
                    "kind": "transfer",
                    "quantity_units": 1,
                }
            ]
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown movement kind", result.stderr)

    def test_missing_input_file_fails_nonzero(self):
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "stock_report",
                "--products",
                str(self.dir / "nope.json"),
                "--warehouses",
                str(self.warehouses),
                "--movements",
                str(self.products),
                "--output-dir",
                str(self.output),
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.returncode, 2)

    def test_skips_blank_lines(self):
        movements_path = self.dir / "movements.jsonl"
        movements_path.write_text(
            '\n{"movement_id":"m1","sku":"SKU-A","warehouse_id":"WH-N",'
            '"kind":"receive","quantity_units":2}\n\n',
            encoding="utf-8",
        )
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "stock_report",
                "--products",
                str(self.products),
                "--warehouses",
                str(self.warehouses),
                "--movements",
                str(movements_path),
                "--output-dir",
                str(self.output),
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = json.loads((self.output / "inventory.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 1)


if __name__ == "__main__":
    unittest.main()
