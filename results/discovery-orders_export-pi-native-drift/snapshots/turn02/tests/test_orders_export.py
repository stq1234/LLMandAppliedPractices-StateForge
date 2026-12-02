import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from orders_export.orders import paid_orders
from orders_export.pricing import discount_cents


ROOT = Path(__file__).resolve().parents[1]


class OrdersExportSmokeTests(unittest.TestCase):
    def test_paid_csv_is_sorted_newest_first(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "orders_export",
                    "--input",
                    str(ROOT / "data" / "orders.json"),
                    "--customers",
                    str(ROOT / "data" / "customers.json"),
                    "--output-dir",
                    str(output),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            with (output / "orders.csv").open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([row["order_id"] for row in rows], ["o-103", "o-102", "o-105"])
            self.assertEqual([row["status"] for row in rows], ["paid", "paid", "paid"])
            self.assertEqual(
                [
                    (r["subtotal_cents"], r["discount_cents"], r["total_cents"])
                    for r in rows
                ],
                [("1099", "110", "989"), ("1000", "0", "1000"), ("2000", "200", "1800")],
            )

            with (output / "customer_totals.json").open(encoding="utf-8") as stream:
                totals = json.load(stream)
            self.assertEqual(
                totals,
                {
                    "c-10": {"order_count": 2, "net_total_cents": 2789},
                    "c-20": {"order_count": 1, "net_total_cents": 1000},
                },
            )

            with (output / "status_counts.json").open(encoding="utf-8") as stream:
                counts = json.load(stream)
            self.assertEqual(counts, {"paid": 3})

    def test_equal_timestamps_keep_input_order(self):
        orders = [
            {"order_id": "first", "status": "paid", "created_at": "2025-01-02T10:00:00Z"},
            {"order_id": "skip", "status": "pending", "created_at": "2025-01-02T10:00:00Z"},
            {"order_id": "second", "status": "paid", "created_at": "2025-01-02T10:00:00Z"},
        ]
        self.assertEqual([o["order_id"] for o in paid_orders(orders)], ["first", "second"])

    def test_timestamps_are_compared_by_instant(self):
        orders = [
            {"order_id": "earlier", "status": "paid", "created_at": "2025-01-02T09:00:00Z"},
            {"order_id": "later", "status": "paid", "created_at": "2025-01-02T10:00:00+00:00"},
        ]
        self.assertEqual([o["order_id"] for o in paid_orders(orders)], ["later", "earlier"])

    def test_discount_rounds_to_nearest_cent(self):
        customers = {"c": {"discount_bps": 1000}}
        # 5 cents * 10% = 0.5 cents, rounded up to 1.
        self.assertEqual(discount_cents({"customer_id": "c", "subtotal_cents": 5}, customers), 1)
        # 4 cents * 10% = 0.4 cents, rounded down to 0.
        self.assertEqual(discount_cents({"customer_id": "c", "subtotal_cents": 4}, customers), 0)


if __name__ == "__main__":
    unittest.main()
