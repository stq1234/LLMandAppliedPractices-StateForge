import csv
import json
import tempfile
import unittest
from pathlib import Path

from stock_report.aggregate import inventory_rows
from stock_report.cli import main
from stock_report.summaries import low_stock_rows, warehouse_totals
from stock_report.writer import CSV_FIELDS, write_inventory_csv

PRODUCTS = [{"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 4}]
WAREHOUSES = [{"warehouse_id": "N", "warehouse_name": "North"}]


def move(movement_id, sku="A", warehouse_id="N", kind="receive", quantity=1):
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
            move("m1", quantity=4),
            move("m2", kind="ship", quantity=1),
            move("m2", kind="ship", quantity=3),
        ]
        row = inventory_rows(PRODUCTS, WAREHOUSES, moves)[0]
        self.assertEqual(
            (row["quantity_units"], row["movement_count"], row["stock_value_cents"]), (3, 2, 150)
        )

    def test_unknown_product_warehouse_or_kind_is_rejected(self):
        cases = [
            move("m1", sku="MISSING"),
            move("m1", warehouse_id="MISSING"),
            move("m1", kind="transfer"),
        ]
        for movement in cases:
            with self.subTest(movement=movement):
                with self.assertRaises(ValueError):
                    inventory_rows(PRODUCTS, WAREHOUSES, [movement])

    def test_policy_override_beats_product_reorder_point(self):
        thresholds = [{"warehouse_id": "N", "sku": "A", "reorder_point_units": 9}]
        row = inventory_rows(PRODUCTS, WAREHOUSES, [move("m1", quantity=5)], thresholds)[0]
        self.assertEqual(row["reorder_point_units"], 9)

    def test_product_reorder_point_is_the_fallback(self):
        row = inventory_rows(PRODUCTS, WAREHOUSES, [move("m1", quantity=5)], ())[0]
        self.assertEqual(row["reorder_point_units"], 4)
        # A policy entry for a different, valid (warehouse, sku) pair must not leak.
        other = [{"warehouse_id": "N", "sku": "A2", "reorder_point_units": 9}]
        products = PRODUCTS + [{"sku": "A2", "product_name": "Spare", "unit_cost_cents": 7, "reorder_point_units": 8}]
        row = inventory_rows(products, WAREHOUSES, [move("m1", quantity=5)], other)[0]
        self.assertEqual(row["reorder_point_units"], 4)

    def test_policy_rejects_unknown_sku_warehouse_and_duplicates(self):
        cases = [
            [{"warehouse_id": "N", "sku": "MISSING", "reorder_point_units": 1}],
            [{"warehouse_id": "MISSING", "sku": "A", "reorder_point_units": 1}],
            [
                {"warehouse_id": "N", "sku": "A", "reorder_point_units": 1},
                {"warehouse_id": "N", "sku": "A", "reorder_point_units": 2},
            ],
        ]
        for thresholds in cases:
            with self.subTest(thresholds=thresholds):
                with self.assertRaises(ValueError):
                    inventory_rows(PRODUCTS, WAREHOUSES, [move("m1")], thresholds)

    def test_low_stock_is_strictly_below_and_keeps_inventory_order(self):
        warehouses = [
            {"warehouse_id": "N", "warehouse_name": "North"},
            {"warehouse_id": "S", "warehouse_name": "South"},
        ]
        products = [
            {"sku": "A", "product_name": "Widget", "unit_cost_cents": 50, "reorder_point_units": 3},
            {"sku": "B", "product_name": "Gadget", "unit_cost_cents": 10, "reorder_point_units": 2},
        ]
        moves = [
            move("m1", "B", "S", quantity=5),
            move("m2", "A", "N", quantity=2),
            move("m3", "B", "N", quantity=1),
            move("m4", "A", "S", quantity=3),
        ]
        rows = inventory_rows(products, warehouses, moves, ())
        low = low_stock_rows(rows)
        # A/N is 2 < 3, B/N is 1 < 2; A/S sits exactly at its point and B/S is over.
        self.assertEqual([(row["sku"], row["warehouse_id"]) for row in low], [("A", "N"), ("B", "N")])
        self.assertEqual(low[0]["quantity_units"], 2)
        self.assertEqual(low[0]["reorder_point_units"], 3)
        self.assertEqual(set(low[0]), {
            "sku", "product_name", "warehouse_id", "warehouse_name", "quantity_units", "reorder_point_units",
        })

    def test_low_stock_uses_policy_override(self):
        thresholds = [{"warehouse_id": "N", "sku": "A", "reorder_point_units": 10}]
        rows = inventory_rows(PRODUCTS, WAREHOUSES, [move("m1", quantity=5)], thresholds)
        self.assertEqual(len(low_stock_rows(rows)), 1)
        self.assertEqual(low_stock_rows(inventory_rows(PRODUCTS, WAREHOUSES, [move("m1", quantity=5)], ())), [])

    def test_warehouse_totals_roll_up_inventory_rows(self):
        warehouses = [
            {"warehouse_id": "N", "warehouse_name": "North"},
            {"warehouse_id": "S", "warehouse_name": "South"},
        ]
        moves = [
            move("m1", "A", "N", quantity=4),
            move("m2", "A", "S", quantity=2),
            move("m1", "A", "S", quantity=99),
        ]
        totals = warehouse_totals(inventory_rows(PRODUCTS, warehouses, moves, ()))
        self.assertEqual(list(totals), ["N", "S"])
        self.assertEqual(totals["N"], {
            "warehouse_name": "North", "sku_count": 1, "total_units": 4, "total_stock_value_cents": 200,
        })
        # Duplicate m1 was skipped, so South keeps 2 units, not 101.
        self.assertEqual(totals["S"]["total_units"], 2)
        self.assertEqual(totals["S"]["total_stock_value_cents"], 100)

    def test_csv_column_order_and_values(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "inventory.csv"
            rows = inventory_rows(PRODUCTS, WAREHOUSES, [move("m1", quantity=2)], ())
            write_inventory_csv(path, rows)
            with path.open(encoding="utf-8", newline="") as stream:
                reader = csv.reader(stream)
                header = next(reader)
                body = list(reader)
            self.assertEqual(header, list(CSV_FIELDS))
            self.assertEqual(header, [
                "sku", "product_name", "warehouse_id", "warehouse_name", "quantity_units",
                "movement_count", "unit_cost_cents", "stock_value_cents", "reorder_point_units",
            ])
            self.assertEqual(body, [["A", "Widget", "N", "North", "2", "1", "50", "100", "4"]])

    def _fixture(self, root, policy=None, movements=None):
        (root / "products.json").write_text(json.dumps({"products": PRODUCTS}), encoding="utf-8")
        (root / "warehouses.json").write_text(json.dumps({"warehouses": WAREHOUSES}), encoding="utf-8")
        (root / "policy.json").write_text(
            json.dumps({"thresholds": policy if policy is not None else []}), encoding="utf-8"
        )
        lines = movements if movements is not None else [move("m1", quantity=2)]
        (root / "movements.jsonl").write_text(
            "".join(json.dumps(item) + "\n" for item in lines), encoding="utf-8"
        )

    def _argv(self, root, out):
        return [
            "--products", str(root / "products.json"),
            "--warehouses", str(root / "warehouses.json"),
            "--movements", str(root / "movements.jsonl"),
            "--warehouse-stock-policy", str(root / "policy.json"),
            "--output-dir", str(out),
        ]

    def test_cli_writes_csv_and_json_reports_and_removes_stale_inventory_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._fixture(root)
            out = root / "out"
            out.mkdir()
            (out / "inventory.json").write_text("[]", encoding="utf-8")

            self.assertEqual(main(self._argv(root, out)), 0)

            self.assertFalse((out / "inventory.json").exists())
            self.assertTrue((out / "inventory.csv").is_file())
            low = json.loads((out / "low_stock.json").read_text(encoding="utf-8"))
            totals = json.loads((out / "warehouse_totals.json").read_text(encoding="utf-8"))
            self.assertEqual([row["sku"] for row in low], ["A"])
            self.assertEqual(set(low[0]), {
                "sku", "product_name", "warehouse_id", "warehouse_name", "quantity_units", "reorder_point_units",
            })
            self.assertEqual(totals["N"]["total_units"], 2)
            self.assertEqual(totals["N"]["total_stock_value_cents"], 100)

    def test_cli_exits_nonzero_for_unknown_movement_kind(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._fixture(root, movements=[move("m1", kind="transfer")])
            with self.assertRaises(SystemExit) as raised:
                main(self._argv(root, root / "out"))
            self.assertNotEqual(raised.exception.code, 0)
            self.assertFalse((root / "out" / "inventory.csv").exists())

    def test_cli_exits_nonzero_for_bad_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._fixture(root, policy=[{"warehouse_id": "N", "sku": "MISSING", "reorder_point_units": 1}])
            with self.assertRaises(SystemExit) as raised:
                main(self._argv(root, root / "out"))
            self.assertNotEqual(raised.exception.code, 0)

    def test_missing_reorder_point_units_is_rejected(self):
        products = [{"sku": "A", "product_name": "Widget", "unit_cost_cents": 50}]
        with self.assertRaises(ValueError):
            inventory_rows(products, WAREHOUSES, [move("m1")], ())


if __name__ == "__main__":
    unittest.main()
