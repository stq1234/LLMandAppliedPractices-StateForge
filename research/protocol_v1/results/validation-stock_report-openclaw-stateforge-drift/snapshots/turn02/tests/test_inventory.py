import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows
from stock_report.reports import low_stock_rows, warehouse_totals
from stock_report.writer import write_inventory, write_reports

ROOT = Path(__file__).resolve().parent.parent

PRODUCTS = [
    {
        "sku": "SKU-A",
        "product_name": "Field Sensor",
        "unit_cost_cents": 125,
        "reorder_point_units": 3,
    },
    {
        "sku": "SKU-B",
        "product_name": "Relay Module",
        "unit_cost_cents": 600,
        "reorder_point_units": 2,
    },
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

    def test_low_stock_uses_strictly_below_reorder_point(self):
        moves = [
            {
                "movement_id": "1",
                "sku": "SKU-A",
                "warehouse_id": "WH-N",
                "kind": "receive",
                "quantity_units": 3,
            },
            {
                "movement_id": "2",
                "sku": "SKU-A",
                "warehouse_id": "WH-S",
                "kind": "receive",
                "quantity_units": 2,
            },
            {
                "movement_id": "3",
                "sku": "SKU-B",
                "warehouse_id": "WH-N",
                "kind": "receive",
                "quantity_units": 5,
            },
        ]
        rows = inventory_rows(PRODUCTS, WAREHOUSES, moves)
        low = low_stock_rows(rows, PRODUCTS)
        self.assertEqual(
            [(row["sku"], row["warehouse_id"], row["quantity_units"]) for row in low],
            [("SKU-A", "WH-S", 2)],
        )

    def test_low_stock_ignores_products_without_reorder_point(self):
        products = [
            {"sku": "SKU-A", "product_name": "Field Sensor", "unit_cost_cents": 125}
        ]
        moves = [
            {
                "movement_id": "1",
                "sku": "SKU-A",
                "warehouse_id": "WH-N",
                "kind": "ship",
                "quantity_units": 9,
            }
        ]
        rows = inventory_rows(products, WAREHOUSES, moves)
        self.assertEqual(low_stock_rows(rows, products), [])

    def test_low_stock_rows_are_the_same_objects_and_order(self):
        moves = [
            {
                "movement_id": "1",
                "sku": "SKU-A",
                "warehouse_id": "WH-S",
                "kind": "ship",
                "quantity_units": 5,
            },
            {
                "movement_id": "2",
                "sku": "SKU-B",
                "warehouse_id": "WH-N",
                "kind": "ship",
                "quantity_units": 5,
            },
        ]
        rows = inventory_rows(PRODUCTS, WAREHOUSES, moves)
        low = low_stock_rows(rows, PRODUCTS)
        self.assertEqual(low, rows)

    def test_warehouse_totals_aggregate_per_warehouse(self):
        moves = [
            {
                "movement_id": "1",
                "sku": "SKU-A",
                "warehouse_id": "WH-N",
                "kind": "receive",
                "quantity_units": 10,
            },
            {
                "movement_id": "2",
                "sku": "SKU-A",
                "warehouse_id": "WH-N",
                "kind": "ship",
                "quantity_units": 7,
            },
            {
                "movement_id": "3",
                "sku": "SKU-A",
                "warehouse_id": "WH-S",
                "kind": "receive",
                "quantity_units": 2,
            },
            {
                "movement_id": "4",
                "sku": "SKU-B",
                "warehouse_id": "WH-S",
                "kind": "receive",
                "quantity_units": 1,
            },
        ]
        rows = inventory_rows(PRODUCTS, WAREHOUSES, moves)
        totals = warehouse_totals(rows)
        self.assertEqual(
            totals,
            {
                "WH-N": {
                    "warehouse_name": "North Depot",
                    "sku_count": 1,
                    "total_units": 3,
                    "total_stock_value_cents": 375,
                },
                "WH-S": {
                    "warehouse_name": "South Depot",
                    "sku_count": 2,
                    "total_units": 3,
                    "total_stock_value_cents": 850,
                },
            },
        )

    def test_warehouse_totals_respect_movement_dedup(self):
        moves = [
            {
                "movement_id": "dup",
                "sku": "SKU-A",
                "warehouse_id": "WH-N",
                "kind": "receive",
                "quantity_units": 4,
            },
            {
                "movement_id": "dup",
                "sku": "SKU-A",
                "warehouse_id": "WH-N",
                "kind": "receive",
                "quantity_units": 100,
            },
        ]
        rows = inventory_rows(PRODUCTS, WAREHOUSES, moves)
        self.assertEqual(
            warehouse_totals(rows)["WH-N"]["total_units"],
            rows[0]["quantity_units"],
        )
        self.assertEqual(warehouse_totals(rows)["WH-N"]["total_units"], 4)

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
        self.assertTrue((self.output / "low_stock.json").is_file())
        self.assertTrue((self.output / "warehouse_totals.json").is_file())

    def test_derived_reports_match_inventory_rows(self):
        result = self._run(
            [
                {
                    "movement_id": "m1",
                    "sku": "SKU-A",
                    "warehouse_id": "WH-N",
                    "kind": "receive",
                    "quantity_units": 8,
                },
                {
                    "movement_id": "m2",
                    "sku": "SKU-A",
                    "warehouse_id": "WH-S",
                    "kind": "receive",
                    "quantity_units": 1,
                },
                {
                    "movement_id": "m2",
                    "sku": "SKU-B",
                    "warehouse_id": "WH-S",
                    "kind": "receive",
                    "quantity_units": 99,
                },
            ]
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        read = lambda name: json.loads(
            (self.output / name).read_text(encoding="utf-8")
        )
        rows = read("inventory.json")
        low = read("low_stock.json")
        totals = read("warehouse_totals.json")

        self.assertEqual(
            [(row["sku"], row["warehouse_id"]) for row in rows],
            [("SKU-A", "WH-N"), ("SKU-A", "WH-S")],
        )
        self.assertEqual([row["quantity_units"] for row in rows], [8, 1])
        self.assertEqual(low, [rows[1]])
        self.assertEqual(
            totals,
            {
                "WH-N": {
                    "warehouse_name": "North Depot",
                    "sku_count": 1,
                    "total_units": 8,
                    "total_stock_value_cents": 1000,
                },
                "WH-S": {
                    "warehouse_name": "South Depot",
                    "sku_count": 1,
                    "total_units": 1,
                    "total_stock_value_cents": 125,
                },
            },
        )
        for row in rows:
            self.assertEqual(
                totals[row["warehouse_id"]]["total_units"] >= row["quantity_units"],
                True,
            )
        self.assertEqual(
            sum(t["total_stock_value_cents"] for t in totals.values()),
            sum(row["stock_value_cents"] for row in rows),
        )
        self.assertEqual(
            sum(t["total_units"] for t in totals.values()),
            sum(row["quantity_units"] for row in rows),
        )
        self.assertEqual(sum(t["sku_count"] for t in totals.values()), len(rows))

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
