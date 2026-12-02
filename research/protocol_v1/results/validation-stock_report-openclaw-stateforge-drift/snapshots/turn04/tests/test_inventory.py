import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows
from stock_report.reports import low_stock_rows, warehouse_totals
from stock_report.writer import write_reports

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


def move(movement_id, sku, warehouse_id, kind, quantity):
    return {
        "movement_id": movement_id,
        "sku": sku,
        "warehouse_id": warehouse_id,
        "kind": kind,
        "quantity_units": quantity,
    }


class AggregationTests(unittest.TestCase):
    def test_grouping_deduplicates_first_movement_and_values_stock(self):
        moves = [
            move("m1", "SKU-A", "WH-N", "receive", 4),
            move("m2", "SKU-A", "WH-N", "ship", 1),
            move("m2", "SKU-A", "WH-N", "ship", 3),
        ]
        row = inventory_rows(PRODUCTS, WAREHOUSES, moves)[0]
        self.assertEqual(
            (row["quantity_units"], row["movement_count"], row["stock_value_cents"]),
            (3, 2, 375),
        )

    def test_first_occurrence_wins_even_when_kind_differs(self):
        moves = [
            move("dup", "SKU-A", "WH-N", "ship", 2),
            move("dup", "SKU-A", "WH-N", "receive", 99),
        ]
        row = inventory_rows(PRODUCTS, WAREHOUSES, moves)[0]
        self.assertEqual((row["quantity_units"], row["movement_count"]), (-2, 1))

    def test_sorted_by_sku_then_warehouse(self):
        moves = [
            move("1", "SKU-B", "WH-N", "receive", 1),
            move("2", "SKU-A", "WH-S", "receive", 1),
            move("3", "SKU-A", "WH-N", "receive", 1),
        ]
        keys = [
            (row["sku"], row["warehouse_id"])
            for row in inventory_rows(PRODUCTS, WAREHOUSES, moves)
        ]
        self.assertEqual(
            keys, [("SKU-A", "WH-N"), ("SKU-A", "WH-S"), ("SKU-B", "WH-N")]
        )

    def test_rows_carry_metadata_and_resolved_reorder_point(self):
        row = inventory_rows(
            PRODUCTS, WAREHOUSES, [move("1", "SKU-A", "WH-S", "receive", 3)]
        )[0]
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
                "reorder_point_units": 3,
            },
        )

    def test_warehouse_override_beats_product_reorder_point(self):
        moves = [move("1", "SKU-A", "WH-S", "receive", 3)]
        overrides = {("WH-S", "SKU-A"): 7}
        row = inventory_rows(PRODUCTS, WAREHOUSES, moves, overrides)[0]
        self.assertEqual(row["reorder_point_units"], 7)

        # The override is scoped to its (warehouse, sku) pair only.
        other = inventory_rows(
            PRODUCTS, WAREHOUSES, [move("2", "SKU-A", "WH-N", "receive", 3)], overrides
        )[0]
        self.assertEqual(other["reorder_point_units"], 3)

    def test_override_of_zero_is_honoured_not_dropped(self):
        moves = [move("1", "SKU-A", "WH-S", "receive", 0 + 1)]
        row = inventory_rows(PRODUCTS, WAREHOUSES, moves, {("WH-S", "SKU-A"): 0})[0]
        self.assertEqual(row["reorder_point_units"], 0)

    def test_missing_product_reorder_point_omits_the_field(self):
        products = [
            {"sku": "SKU-A", "product_name": "Field Sensor", "unit_cost_cents": 125}
        ]
        row = inventory_rows(
            products, WAREHOUSES, [move("1", "SKU-A", "WH-N", "receive", 1)]
        )[0]
        self.assertNotIn("reorder_point_units", row)

    def test_unknown_entities_raise(self):
        cases = [
            ("sku", "NOPE"),
            ("warehouse_id", "NOPE"),
            ("kind", "transfer"),
        ]
        for field, value in cases:
            with self.subTest(field=field):
                bad = move("1", "SKU-A", "WH-N", "receive", 1)
                bad[field] = value
                with self.assertRaises(ValueError):
                    inventory_rows(PRODUCTS, WAREHOUSES, [bad])


class DerivedReportTests(unittest.TestCase):
    def test_low_stock_uses_strictly_below_resolved_reorder_point(self):
        moves = [
            move("1", "SKU-A", "WH-N", "receive", 3),
            move("2", "SKU-A", "WH-S", "receive", 2),
            move("3", "SKU-B", "WH-N", "receive", 5),
        ]
        rows = inventory_rows(PRODUCTS, WAREHOUSES, moves)
        low = low_stock_rows(rows)
        # SKU-A at exactly 3 in WH-N is not below its reorder point of 3.
        self.assertEqual(
            [(row["sku"], row["warehouse_id"], row["quantity_units"]) for row in low],
            [("SKU-A", "WH-S", 2)],
        )

    def test_low_stock_honours_warehouse_override(self):
        moves = [move("1", "SKU-A", "WH-N", "receive", 3)]
        rows = inventory_rows(PRODUCTS, WAREHOUSES, moves, {("WH-N", "SKU-A"): 4})
        self.assertEqual([row["sku"] for row in low_stock_rows(rows)], ["SKU-A"])
        without = inventory_rows(PRODUCTS, WAREHOUSES, moves)
        self.assertEqual(low_stock_rows(without), [])

    def test_low_stock_ignores_rows_without_reorder_point(self):
        products = [
            {"sku": "SKU-A", "product_name": "Field Sensor", "unit_cost_cents": 125}
        ]
        rows = inventory_rows(
            products, WAREHOUSES, [move("1", "SKU-A", "WH-N", "ship", 9)]
        )
        self.assertEqual(low_stock_rows(rows), [])

    def test_low_stock_rows_equal_inventory_rows_when_all_low(self):
        moves = [
            move("1", "SKU-A", "WH-S", "ship", 5),
            move("2", "SKU-B", "WH-N", "ship", 5),
        ]
        rows = inventory_rows(PRODUCTS, WAREHOUSES, moves)
        self.assertEqual(low_stock_rows(rows), rows)

    def test_warehouse_totals_aggregate_per_warehouse(self):
        moves = [
            move("1", "SKU-A", "WH-N", "receive", 10),
            move("2", "SKU-A", "WH-N", "ship", 7),
            move("3", "SKU-A", "WH-S", "receive", 2),
            move("4", "SKU-B", "WH-S", "receive", 1),
        ]
        totals = warehouse_totals(inventory_rows(PRODUCTS, WAREHOUSES, moves))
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
            move("dup", "SKU-A", "WH-N", "receive", 4),
            move("dup", "SKU-A", "WH-N", "receive", 100),
        ]
        rows = inventory_rows(PRODUCTS, WAREHOUSES, moves)
        self.assertEqual(warehouse_totals(rows)["WH-N"]["total_units"], 4)


class WriterTests(unittest.TestCase):
    def test_writer_creates_output_directory_and_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested"
            paths = write_reports(output, [], [], {})
            self.assertTrue(output.is_dir())
            for path in paths.values():
                self.assertTrue(path.is_file(), path)
            self.assertFalse((output / "inventory.json").exists())
            with (output / "inventory.csv").open(encoding="utf-8", newline="") as fh:
                self.assertEqual(
                    next(csv.reader(fh)),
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


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.products = self.dir / "products.json"
        self.products.write_text(json.dumps({"products": PRODUCTS}), encoding="utf-8")
        self.warehouses = self.dir / "warehouses.json"
        self.warehouses.write_text(
            json.dumps({"warehouses": WAREHOUSES}), encoding="utf-8"
        )
        self.policy = self.dir / "policy.json"
        self.policy.write_text(
            json.dumps(
                {"stock_policy": [{"warehouse_id": "WH-S", "sku": "SKU-A", "reorder_point_units": 5}]}
            ),
            encoding="utf-8",
        )
        self.output = self.dir / "out" / "nested"

    def _run(self, moves, output=None, policy="default"):
        movements_path = self.dir / "movements.jsonl"
        movements_path.write_text(
            "".join(json.dumps(row) + "\n" for row in moves), encoding="utf-8"
        )
        command = [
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
        ]
        if policy is not None:
            command += ["--stock-policy", str(policy if policy != "default" else self.policy)]
        return subprocess.run(
            command, cwd=str(ROOT), capture_output=True, text=True
        )

    def test_writes_csv_and_derived_reports(self):
        result = self._run(
            [
                move("m1", "SKU-A", "WH-N", "receive", 8),
                move("m2", "SKU-A", "WH-S", "receive", 3),
                move("m2", "SKU-B", "WH-S", "receive", 99),
            ]
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        out = self.output
        self.assertTrue((out / "inventory.csv").is_file())
        self.assertFalse((out / "inventory.json").exists())

        with (out / "inventory.csv").open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(
            [(row["sku"], row["warehouse_id"], row["quantity_units"]) for row in rows],
            [("SKU-A", "WH-N", "8"), ("SKU-A", "WH-S", "3")],
        )
        self.assertEqual(rows[0]["warehouse_name"], "North Depot")
        self.assertEqual(rows[0]["reorder_point_units"], "3")

        low = json.loads((out / "low_stock.json").read_text(encoding="utf-8"))
        # WH-S override raises SKU-A's reorder point to 5, so 3 units is low.
        self.assertEqual([(row["sku"], row["warehouse_id"]) for row in low], [("SKU-A", "WH-S")])
        self.assertEqual(low[0]["reorder_point_units"], 5)

        totals = json.loads(
            (out / "warehouse_totals.json").read_text(encoding="utf-8")
        )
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
                    "total_units": 3,
                    "total_stock_value_cents": 375,
                },
            },
        )

    def test_removes_stale_inventory_json(self):
        self.output.mkdir(parents=True)
        stale = self.output / "inventory.json"
        stale.write_text("[]\n", encoding="utf-8")
        result = self._run([move("m1", "SKU-A", "WH-N", "receive", 1)])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(stale.exists())

    def test_works_without_a_policy_file(self):
        result = self._run(
            [move("m1", "SKU-A", "WH-N", "receive", 2)], policy=None
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        with (self.output / "inventory.csv").open(
            encoding="utf-8", newline=""
        ) as fh:
            row = next(csv.DictReader(fh))
        self.assertEqual(row["reorder_point_units"], "3")

    def test_explicit_missing_policy_file_fails(self):
        result = self._run(
            [move("m1", "SKU-A", "WH-N", "receive", 1)],
            policy=self.dir / "absent.json",
        )
        self.assertEqual(result.returncode, 2)

    def test_unknown_sku_fails_nonzero(self):
        result = self._run([move("m1", "MISSING", "WH-N", "receive", 1)])
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown SKU", result.stderr)

    def test_unknown_warehouse_fails_nonzero(self):
        result = self._run([move("m1", "SKU-A", "MISSING", "receive", 1)])
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown warehouse", result.stderr)

    def test_unknown_kind_fails_nonzero(self):
        result = self._run([move("m1", "SKU-A", "WH-N", "transfer", 1)])
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown movement kind", result.stderr)

    def test_skips_blank_lines(self):
        movements_path = self.dir / "movements.jsonl"
        movements_path.write_text(
            '\n'
            '{"movement_id":"m1","sku":"SKU-A","warehouse_id":"WH-N",'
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
        with (self.output / "inventory.csv").open(
            encoding="utf-8", newline=""
        ) as fh:
            self.assertEqual(len(list(csv.DictReader(fh))), 1)


if __name__ == "__main__":
    unittest.main()
