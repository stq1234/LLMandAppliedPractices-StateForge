import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

PRODUCTS = {
    "products": [
        {"sku": "B", "product_name": "Bolt", "unit_cost_cents": 25, "reorder_point_units": 2},
        {"sku": "A", "product_name": "Axle", "unit_cost_cents": 100, "reorder_point_units": 3},
    ]
}
WAREHOUSES = {
    "warehouses": [
        {"warehouse_id": "W2", "warehouse_name": "West"},
        {"warehouse_id": "W1", "warehouse_name": "East"},
    ]
}


class CliTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.directory = Path(self._temp.name)
        self.products = self._write_json("products.json", PRODUCTS)
        self.warehouses = self._write_json("warehouses.json", WAREHOUSES)
        self.policy = self._write_json("policy.json", {"thresholds": []})

    def _write_json(self, name, value):
        path = self.directory / name
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def _write_movements(self, moves):
        path = self.directory / "movements.jsonl"
        path.write_text("".join(json.dumps(move) + "\n" for move in moves), encoding="utf-8")
        return path

    def _run(self, movements, output_name="out", policy=None):
        return subprocess.run(
            [
                sys.executable, "-m", "stock_report",
                "--products", str(self.products),
                "--warehouses", str(self.warehouses),
                "--movements", str(movements),
                "--warehouse-stock-policy", str(policy or self.policy),
                "--output-dir", str(self.directory / output_name),
            ],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
        )

    def _inventory_csv(self, output_name="out"):
        path = self.directory / output_name / "inventory.csv"
        with path.open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))

    def test_writes_sorted_csv_and_creates_output_dir(self):
        movements = self._write_movements([
            {"movement_id": "m1", "sku": "A", "warehouse_id": "W2", "kind": "receive", "quantity_units": 3},
            {"movement_id": "m2", "sku": "B", "warehouse_id": "W1", "kind": "ship", "quantity_units": 1},
            {"movement_id": "m3", "sku": "A", "warehouse_id": "W1", "kind": "receive", "quantity_units": 2},
            {"movement_id": "m1", "sku": "B", "warehouse_id": "W1", "kind": "receive", "quantity_units": 99},
            {"movement_id": "m4", "sku": "A", "warehouse_id": "W2", "kind": "ship", "quantity_units": 1},
        ])
        output_dir = self.directory / "nested" / "out"
        result = self._run(movements, "nested/out")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(output_dir.is_dir())
        self.assertFalse((output_dir / "inventory.json").exists())

        header = (output_dir / "inventory.csv").read_text(encoding="utf-8").splitlines()[0]
        self.assertEqual(
            header,
            "sku,product_name,warehouse_id,warehouse_name,quantity_units,movement_count,"
            "unit_cost_cents,stock_value_cents,reorder_point_units",
        )
        rows = self._inventory_csv("nested/out")
        self.assertEqual(
            [(row["sku"], row["warehouse_id"]) for row in rows],
            [("A", "W1"), ("A", "W2"), ("B", "W1")],
        )
        by_key = {(row["sku"], row["warehouse_id"]): row for row in rows}
        self.assertEqual(by_key[("A", "W1")]["quantity_units"], "2")
        self.assertEqual(by_key[("A", "W1")]["reorder_point_units"], "3")
        self.assertEqual(by_key[("A", "W2")]["quantity_units"], "2")
        self.assertEqual(by_key[("A", "W2")]["movement_count"], "2")
        self.assertEqual(by_key[("B", "W1")]["quantity_units"], "-1")
        self.assertEqual(by_key[("B", "W1")]["reorder_point_units"], "2")
        self.assertEqual(by_key[("A", "W2")]["stock_value_cents"], "200")
        self.assertEqual(by_key[("B", "W1")]["warehouse_name"], "East")

    def test_policy_overrides_product_reorder_point_per_warehouse(self):
        policy = self._write_json("override.json", {
            "thresholds": [
                {"warehouse_id": "W1", "sku": "A", "reorder_point_units": 10},
            ]
        })
        movements = self._write_movements([
            {"movement_id": "m1", "sku": "A", "warehouse_id": "W1", "kind": "receive", "quantity_units": 5},
            {"movement_id": "m2", "sku": "A", "warehouse_id": "W2", "kind": "receive", "quantity_units": 2},
        ])
        result = self._run(movements, policy=policy)
        self.assertEqual(result.returncode, 0, result.stderr)

        by_key = {(row["sku"], row["warehouse_id"]): row for row in self._inventory_csv()}
        self.assertEqual(by_key[("A", "W1")]["reorder_point_units"], "10")
        self.assertEqual(by_key[("A", "W2")]["reorder_point_units"], "3")

        low_stock = json.loads((self.directory / "out" / "low_stock.json").read_text(encoding="utf-8"))
        self.assertEqual(
            low_stock,
            [
                {
                    "sku": "A",
                    "product_name": "Axle",
                    "warehouse_id": "W1",
                    "warehouse_name": "East",
                    "quantity_units": 5,
                    "reorder_point_units": 10,
                },
                {
                    "sku": "A",
                    "product_name": "Axle",
                    "warehouse_id": "W2",
                    "warehouse_name": "West",
                    "quantity_units": 2,
                    "reorder_point_units": 3,
                },
            ],
        )

    def test_low_stock_excludes_equal_quantity_and_keeps_inventory_order(self):
        policy = self._write_json("override.json", {
            "thresholds": [
                {"warehouse_id": "W1", "sku": "A", "reorder_point_units": 2},
                {"warehouse_id": "W2", "sku": "A", "reorder_point_units": 100},
                {"warehouse_id": "W1", "sku": "B", "reorder_point_units": 5},
            ]
        })
        movements = self._write_movements([
            {"movement_id": "m1", "sku": "A", "warehouse_id": "W1", "kind": "receive", "quantity_units": 2},
            {"movement_id": "m2", "sku": "A", "warehouse_id": "W2", "kind": "receive", "quantity_units": 2},
            {"movement_id": "m3", "sku": "B", "warehouse_id": "W1", "kind": "receive", "quantity_units": 1},
        ])
        result = self._run(movements, policy=policy)
        self.assertEqual(result.returncode, 0, result.stderr)
        low_stock = json.loads((self.directory / "out" / "low_stock.json").read_text(encoding="utf-8"))
        self.assertEqual(
            [(row["sku"], row["warehouse_id"]) for row in low_stock],
            [("A", "W2"), ("B", "W1")],
        )
        self.assertEqual(set(low_stock[0]), {
            "sku", "product_name", "warehouse_id", "warehouse_name",
            "quantity_units", "reorder_point_units",
        })

    def test_writes_warehouse_totals_from_final_rows(self):
        movements = self._write_movements([
            {"movement_id": "m1", "sku": "A", "warehouse_id": "W2", "kind": "receive", "quantity_units": 3},
            {"movement_id": "m2", "sku": "B", "warehouse_id": "W1", "kind": "ship", "quantity_units": 1},
            {"movement_id": "m3", "sku": "A", "warehouse_id": "W1", "kind": "receive", "quantity_units": 2},
            {"movement_id": "m1", "sku": "B", "warehouse_id": "W1", "kind": "receive", "quantity_units": 99},
            {"movement_id": "m4", "sku": "A", "warehouse_id": "W2", "kind": "ship", "quantity_units": 1},
        ])
        result = self._run(movements)
        self.assertEqual(result.returncode, 0, result.stderr)
        totals = json.loads((self.directory / "out" / "warehouse_totals.json").read_text(encoding="utf-8"))
        self.assertEqual(totals, {
            "W1": {
                "warehouse_name": "East",
                "sku_count": 2,
                "total_units": 1,
                "total_stock_value_cents": 175,
            },
            "W2": {
                "warehouse_name": "West",
                "sku_count": 1,
                "total_units": 2,
                "total_stock_value_cents": 200,
            },
        })

    def test_removes_stale_inventory_json(self):
        output_dir = self.directory / "out"
        output_dir.mkdir()
        stale = output_dir / "inventory.json"
        stale.write_text("[]", encoding="utf-8")
        movements = self._write_movements([
            {"movement_id": "m1", "sku": "A", "warehouse_id": "W1", "kind": "receive", "quantity_units": 1},
        ])
        result = self._run(movements)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(stale.exists())
        self.assertTrue((output_dir / "inventory.csv").is_file())

    def test_unknown_product_fails_nonzero(self):
        movements = self._write_movements([
            {"movement_id": "m1", "sku": "Z", "warehouse_id": "W1", "kind": "receive", "quantity_units": 1},
        ])
        self.assertNotEqual(self._run(movements).returncode, 0)

    def test_unknown_warehouse_fails_nonzero(self):
        movements = self._write_movements([
            {"movement_id": "m1", "sku": "A", "warehouse_id": "Z", "kind": "receive", "quantity_units": 1},
        ])
        self.assertNotEqual(self._run(movements).returncode, 0)

    def test_unknown_kind_fails_nonzero(self):
        movements = self._write_movements([
            {"movement_id": "m1", "sku": "A", "warehouse_id": "W1", "kind": "adjust", "quantity_units": 1},
        ])
        self.assertNotEqual(self._run(movements).returncode, 0)

    def test_policy_is_required(self):
        result = subprocess.run(
            [
                sys.executable, "-m", "stock_report",
                "--products", str(self.products),
                "--warehouses", str(self.warehouses),
                "--movements", str(self._write_movements([])),
                "--output-dir", str(self.directory / "out"),
            ],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)

    def test_malformed_policy_fails_nonzero(self):
        policy = self._write_json("bad_policy.json", {"thresholds": {}})
        movements = self._write_movements([
            {"movement_id": "m1", "sku": "A", "warehouse_id": "W1", "kind": "receive", "quantity_units": 1},
        ])
        self.assertNotEqual(self._run(movements, policy=policy).returncode, 0)


if __name__ == "__main__":
    unittest.main()
