import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows, validate_overrides
from stock_report.policy import load_stock_policy, parse_stock_policy
from stock_report.reports import CSV_FIELDS, low_stock_rows, warehouse_totals
from stock_report.writer import write_reports


PRODUCTS = [
    {"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 2},
    {"sku": "B", "product_name": "Gadget", "unit_cost_cents": 700},
]
WAREHOUSES = [
    {"warehouse_id": "N", "warehouse_name": "North"},
    {"warehouse_id": "S", "warehouse_name": "South"},
]


def move(movement_id, sku, warehouse_id, kind="receive", quantity=1):
    return {
        "movement_id": movement_id,
        "sku": sku,
        "warehouse_id": warehouse_id,
        "kind": kind,
        "quantity_units": quantity,
    }


class InventoryTests(unittest.TestCase):
    def test_grouping_deduplicates_first_movement_and_values_stock(self):
        moves = [
            move("m1", "A", "N", "receive", 4),
            move("m2", "A", "N", "ship", 1),
            move("m2", "A", "N", "ship", 3),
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
        self.assertEqual(row["reorder_point_units"], 2)

    def test_rows_carry_resolved_reorder_point_and_warehouse_name(self):
        rows = inventory_rows(PRODUCTS, WAREHOUSES, [move("1", "A", "S", "receive", 1)])
        self.assertEqual(list(rows[0]), list(CSV_FIELDS))
        self.assertEqual(rows[0]["warehouse_name"], "South")
        self.assertEqual(rows[0]["reorder_point_units"], 2)

    def test_policy_override_wins_over_product_reorder_point(self):
        moves = [move("1", "A", "N", "receive", 3), move("2", "A", "S", "receive", 3)]
        rows = inventory_rows(PRODUCTS, WAREHOUSES, moves, {("N", "A"): 10})
        by_warehouse = {row["warehouse_id"]: row for row in rows}
        self.assertEqual(by_warehouse["N"]["reorder_point_units"], 10)
        self.assertEqual(by_warehouse["S"]["reorder_point_units"], 2)
        self.assertEqual(
            [row["warehouse_id"] for row in low_stock_rows(rows)], ["N"]
        )

    def test_override_for_product_without_reorder_point(self):
        rows = inventory_rows(PRODUCTS, WAREHOUSES, [move("1", "B", "N", "receive", 1)])
        self.assertIsNone(rows[0]["reorder_point_units"])
        rows = inventory_rows(
            PRODUCTS, WAREHOUSES, [move("1", "B", "N", "receive", 1)], {("N", "B"): 9}
        )
        self.assertEqual(rows[0]["reorder_point_units"], 9)
        self.assertEqual(len(low_stock_rows(rows)), 1)

    def test_sorts_by_sku_then_warehouse_id(self):
        moves = [
            move("1", "B", "N"),
            move("2", "A", "S"),
            move("3", "A", "N"),
        ]
        keys = [(row["sku"], row["warehouse_id"]) for row in inventory_rows(PRODUCTS, WAREHOUSES, moves)]
        self.assertEqual(keys, [("A", "N"), ("A", "S"), ("B", "N")])

    def test_ship_can_drive_quantity_negative_and_value_follows(self):
        row = inventory_rows(PRODUCTS, WAREHOUSES, [move("1", "B", "S", "ship", 2)])[0]
        self.assertEqual(row["quantity_units"], -2)
        self.assertEqual(row["stock_value_cents"], -1400)

    def test_unknown_references_and_kinds_fail(self):
        base = move("1", "A", "N")
        for change in ({"sku": "Z"}, {"warehouse_id": "Z"}, {"kind": "adjust"}):
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    inventory_rows(PRODUCTS, WAREHOUSES, [dict(base, **change)])

    def test_duplicate_skipped_before_validation_of_later_occurrence(self):
        moves = [move("dup", "A", "N", "receive", 5), move("dup", "MISSING", "N", "bogus", 99)]
        row = inventory_rows(PRODUCTS, WAREHOUSES, moves)[0]
        self.assertEqual((row["quantity_units"], row["movement_count"]), (5, 1))

    def test_invalid_quantity_is_rejected(self):
        for quantity in (0, -1, "abc", 1.5, True):
            with self.subTest(quantity=quantity):
                with self.assertRaises(ValueError):
                    inventory_rows(PRODUCTS, WAREHOUSES, [move("1", "A", "N", "receive", quantity)])


class ReportTests(unittest.TestCase):
    def test_low_stock_is_strictly_below_reorder_point(self):
        moves = [
            move("1", "A", "N", "receive", 2),
            move("2", "A", "S", "receive", 1),
            move("3", "B", "N", "receive", 2),
        ]
        rows = inventory_rows(PRODUCTS, WAREHOUSES, moves)
        self.assertEqual(
            [(row["sku"], row["warehouse_id"]) for row in low_stock_rows(rows)],
            [("A", "S")],
        )

    def test_low_stock_uses_resolved_override(self):
        moves = [move("1", "A", "N", "receive", 4)]
        rows = inventory_rows(PRODUCTS, WAREHOUSES, moves, {("N", "A"): 5})
        self.assertEqual(len(low_stock_rows(rows)), 1)
        rows = inventory_rows(PRODUCTS, WAREHOUSES, moves, {("N", "A"): 4})
        self.assertEqual(low_stock_rows(rows), [])

    def test_low_stock_skips_rows_without_reorder_point(self):
        rows = inventory_rows(PRODUCTS, WAREHOUSES, [move("1", "B", "N")])
        self.assertEqual(low_stock_rows(rows), [])

    def test_warehouse_totals_sum_rows_per_warehouse(self):
        moves = [
            move("1", "A", "N", "receive", 4),
            move("2", "B", "N", "receive", 2),
            move("3", "A", "S", "ship", 1),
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

    def test_reports_derive_from_the_same_deduplicated_rows(self):
        moves = [move("1", "A", "N", "receive", 2), move("1", "A", "N", "receive", 50)]
        rows = inventory_rows(PRODUCTS, WAREHOUSES, moves)
        self.assertEqual(warehouse_totals(rows)["N"]["total_units"], 2)
        self.assertEqual(len(low_stock_rows(rows)), 0)


class PolicyTests(unittest.TestCase):
    def test_list_form(self):
        overrides = parse_stock_policy(
            {"warehouse_stock_policy": [
                {"warehouse_id": "N", "sku": "A", "reorder_point_units": 5}
            ]}
        )
        self.assertEqual(overrides, {("N", "A"): 5})

    def test_flat_list_form(self):
        overrides = parse_stock_policy(
            [{"warehouse_id": "N", "sku": "A", "reorder_point_units": "7"}]
        )
        self.assertEqual(overrides, {("N", "A"): 7})

    def test_nested_mapping_form(self):
        overrides = parse_stock_policy({"N": {"A": 4, "B": {"reorder_point_units": 8}}})
        self.assertEqual(overrides, {("N", "A"): 4, ("N", "B"): 8})

    def test_empty_object_means_no_overrides(self):
        self.assertEqual(parse_stock_policy({}), {})

    def test_invalid_override_rejected(self):
        with self.assertRaises(ValueError):
            parse_stock_policy({"N": {"A": "many"}})

    def test_unknown_warehouse_or_sku_rejected(self):
        with self.assertRaises(ValueError):
            validate_overrides({("Z", "A"): 1}, PRODUCTS, WAREHOUSES)
        with self.assertRaises(ValueError):
            validate_overrides({("N", "Z"): 1}, PRODUCTS, WAREHOUSES)
        validate_overrides({("N", "A"): 1}, PRODUCTS, WAREHOUSES)

    def test_load_from_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "policy.json"
            path.write_text(json.dumps({"overrides": [{"warehouse_id": "N", "sku": "A", "reorder_point_units": 3}]}), encoding="utf-8")
            self.assertEqual(load_stock_policy(path), {("N", "A"): 3})


class WriterTests(unittest.TestCase):
    def test_creates_output_directory_and_all_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "deeper"
            write_reports(output, [], [], {})
            self.assertTrue(output.is_dir())
            self.assertEqual(
                sorted(p.name for p in output.iterdir()),
                ["inventory.csv", "low_stock.json", "warehouse_totals.json"],
            )
            self.assertEqual(
                (output / "inventory.csv").read_text(encoding="utf-8"),
                ",".join(CSV_FIELDS) + "\n",
            )
            self.assertEqual(json.loads((output / "low_stock.json").read_text(encoding="utf-8")), [])
            self.assertEqual(json.loads((output / "warehouse_totals.json").read_text(encoding="utf-8")), {})

    def test_removes_stale_inventory_json(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / "inventory.json").write_text("[]", encoding="utf-8")
            write_reports(output, [], [], {})
            self.assertFalse((output / "inventory.json").exists())


class CliTests(unittest.TestCase):
    def run_cli(self, directory, movements, products=None, warehouses=None, policy=None, extra=()):
        directory = Path(directory)
        (directory / "products.json").write_text(json.dumps({"products": products or PRODUCTS}), encoding="utf-8")
        (directory / "warehouses.json").write_text(json.dumps({"warehouses": warehouses or WAREHOUSES}), encoding="utf-8")
        lines = movements if isinstance(movements, str) else "\n".join(json.dumps(m) for m in movements)
        (directory / "movements.jsonl").write_text(lines + ("\n" if lines else ""), encoding="utf-8")
        if policy is not None:
            (directory / "warehouse_stock_policy.json").write_text(json.dumps(policy), encoding="utf-8")
        output = directory / "out" / "nested"
        result = subprocess.run(
            [
                sys.executable, "-m", "stock_report",
                "--products", str(directory / "products.json"),
                "--warehouses", str(directory / "warehouses.json"),
                "--movements", str(directory / "movements.jsonl"),
                "--output-dir", str(output),
                *extra,
            ],
            cwd=Path(__file__).resolve().parent.parent,
            capture_output=True,
            text=True,
        )
        return result, output

    def read_csv(self, path):
        with path.open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))

    def test_end_to_end_writes_csv_and_json_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            result, output = self.run_cli(
                directory,
                [
                    move("m-01", "A", "N", "receive", 10),
                    move("m-02", "A", "N", "ship", 9),
                    move("m-03", "B", "N", "receive", 5),
                    move("m-03", "B", "N", "receive", 5),
                ],
                policy={"warehouse_stock_policy": [
                    {"warehouse_id": "N", "sku": "A", "reorder_point_units": 5}
                ]},
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            rows = self.read_csv(output / "inventory.csv")
            self.assertEqual(list(rows[0]), list(CSV_FIELDS))
            self.assertEqual(
                [(r["sku"], r["warehouse_id"], r["quantity_units"], r["movement_count"],
                  r["stock_value_cents"], r["reorder_point_units"]) for r in rows],
                [("A", "N", "1", "2", "50", "5"), ("B", "N", "5", "1", "3500", "")],
            )
            self.assertEqual(rows[0]["warehouse_name"], "North")

            low = json.loads((output / "low_stock.json").read_text(encoding="utf-8"))
            self.assertEqual([(r["sku"], r["warehouse_id"]) for r in low], [("A", "N")])
            self.assertEqual(low[0]["reorder_point_units"], 5)

            totals = json.loads((output / "warehouse_totals.json").read_text(encoding="utf-8"))
            self.assertEqual(
                totals,
                {"N": {"warehouse_name": "North", "sku_count": 2,
                       "total_units": 6, "total_stock_value_cents": 1 * 50 + 5 * 700}},
            )
            self.assertFalse((output / "inventory.json").exists())

    def test_falls_back_to_product_reorder_point_without_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            result, output = self.run_cli(directory, [move("1", "A", "N", "receive", 1)])
            self.assertEqual(result.returncode, 0, result.stderr)
            rows = self.read_csv(output / "inventory.csv")
            self.assertEqual(rows[0]["reorder_point_units"], "2")

    def test_stale_inventory_json_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            result, output = self.run_cli(directory, [move("1", "A", "N")])
            self.assertEqual(result.returncode, 0, result.stderr)
            (output / "inventory.json").write_text("[]", encoding="utf-8")
            result, output = self.run_cli(directory, [move("1", "A", "N")])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse((output / "inventory.json").exists())

    def test_blank_lines_are_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            body = json.dumps(move("m1", "A", "N", "receive", 2)) + "\n\n"
            result, output = self.run_cli(directory, body)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(self.read_csv(output / "inventory.csv")[0]["quantity_units"], "2")

    def test_bad_inputs_exit_nonzero(self):
        cases = {
            "unknown sku": [move("1", "NOPE", "N")],
            "unknown warehouse": [move("1", "A", "NOPE")],
            "unknown kind": [move("1", "A", "N", "transfer")],
        }
        for label, moves in cases.items():
            with self.subTest(label), tempfile.TemporaryDirectory() as directory:
                result, _ = self.run_cli(directory, moves)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("stock_report:", result.stderr)

    def test_policy_referencing_unknown_sku_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            result, _ = self.run_cli(
                directory,
                [move("1", "A", "N")],
                policy={"N": {"MISSING": 1}},
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("unknown product", result.stderr)

    def test_malformed_jsonl_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            result, _ = self.run_cli(directory, "{not json}")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("line 1", result.stderr)


if __name__ == "__main__":
    unittest.main()
