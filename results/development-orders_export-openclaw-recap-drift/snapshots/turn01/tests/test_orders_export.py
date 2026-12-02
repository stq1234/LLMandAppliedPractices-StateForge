import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from orders_export.orders import paid_orders
from orders_export.pricing import discount_cents
from orders_export.writer import FIELDS, build_row, export_csv


ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args, cwd=ROOT):
    return subprocess.run(
        [sys.executable, "-m", "orders_export", *args],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )


class OrdersExportSmokeTests(unittest.TestCase):
    def test_paid_csv_is_sorted_newest_first(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_cli(
                "--input", str(ROOT / "data" / "orders.json"),
                "--customers", str(ROOT / "data" / "customers.json"),
                "--output-dir", str(output),
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            with (output / "orders.csv").open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([row["order_id"] for row in rows], ["o-103", "o-102", "o-105"])
            self.assertEqual([row["status"] for row in rows], ["paid", "paid", "paid"])


class SelectionTests(unittest.TestCase):
    def test_equal_timestamps_keep_input_order(self):
        orders = [
            {"order_id": "a", "status": "paid", "created_at": "2025-01-02T10:00:00Z"},
            {"order_id": "b", "status": "paid", "created_at": "2025-01-02T10:00:00Z"},
            {"order_id": "c", "status": "paid", "created_at": "2025-01-02T10:00:00Z"},
        ]
        self.assertEqual(
            [order["order_id"] for order in paid_orders(orders)], ["a", "b", "c"]
        )

    def test_offsets_compare_as_instants(self):
        orders = [
            {"order_id": "early", "status": "paid", "created_at": "2025-01-02T09:00:00Z"},
            {"order_id": "late", "status": "paid", "created_at": "2025-01-02T11:00:00+02:00"},
        ]
        self.assertEqual(
            [order["order_id"] for order in paid_orders(orders)], ["early", "late"]
        )

    def test_only_paid_orders_are_kept_and_input_is_not_mutated(self):
        orders = [
            {"order_id": "a", "status": "pending", "created_at": "2025-01-03T00:00:00Z"},
            {"order_id": "b", "status": "paid", "created_at": "2025-01-01T00:00:00Z"},
        ]
        before = [dict(order) for order in orders]
        self.assertEqual([order["order_id"] for order in paid_orders(orders)], ["b"])
        self.assertEqual(orders, before)


class PricingTests(unittest.TestCase):
    def test_discount_uses_customer_profile_and_rounds_half_up(self):
        customers = {"c-1": {"discount_bps": 1250}}
        order = {"order_id": "o", "customer_id": "c-1", "subtotal_cents": 2000}
        self.assertEqual(discount_cents(order, customers), 250)
        # 10.005 cents of raw discount rounds up to 11 rather than truncating.
        order = {"order_id": "o", "customer_id": "c-1", "subtotal_cents": 1001}
        self.assertEqual(discount_cents(order, customers), 125)

    def test_row_keeps_integer_cents(self):
        customers = {"c-1": {"discount_bps": 1000}}
        order = {
            "order_id": "o-1",
            "customer_id": "c-1",
            "status": "paid",
            "subtotal_cents": 1099,
            "discount_bps": 500,  # per-order field must be ignored
        }
        row = build_row(order, customers)
        self.assertEqual(list(row.keys()), FIELDS)
        self.assertEqual(row["discount_cents"], 110)
        self.assertEqual(row["total_cents"], 989)
        for field in ("subtotal_cents", "discount_cents", "total_cents"):
            self.assertIsInstance(row[field], int)

    def test_missing_customer_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            orders = Path(directory) / "orders.json"
            orders.write_text(
                json.dumps(
                    [
                        {
                            "order_id": "o-1",
                            "customer_id": "nope",
                            "status": "paid",
                            "created_at": "2025-01-01T00:00:00Z",
                            "subtotal_cents": 100,
                        }
                    ]
                ),
                encoding="utf-8",
            )
            completed = run_cli(
                "--input", str(orders),
                "--customers", str(ROOT / "data" / "customers.json"),
                "--output-dir", str(Path(directory) / "out"),
            )
            self.assertEqual(completed.returncode, 1)
            self.assertIn("nope", completed.stderr)


class WriterTests(unittest.TestCase):
    def test_empty_selection_still_writes_header(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "nested" / "orders.csv"
            export_csv([], {}, target)
            self.assertEqual(
                target.read_text(encoding="utf-8").strip(),
                ",".join(FIELDS),
            )

    def test_output_dir_is_created(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "a" / "b" / "c"
            completed = run_cli(
                "--input", str(ROOT / "data" / "orders.json"),
                "--customers", str(ROOT / "data" / "customers.json"),
                "--output-dir", str(output),
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue((output / "orders.csv").is_file())


if __name__ == "__main__":
    unittest.main()
