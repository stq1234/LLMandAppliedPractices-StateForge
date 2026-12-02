import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from orders_export.orders import paid_orders
from orders_export.pricing import discount_cents, net_cents
from orders_export.writer import build_customer_totals, build_status_counts


ROOT = Path(__file__).resolve().parents[1]


class PricingTests(unittest.TestCase):
    def test_discount_uses_customer_profile_rate_not_order_rate(self):
        order = {"customer_id": "c-10", "subtotal_cents": 1000, "discount_bps": 9999}
        customers = {"c-10": {"discount_bps": 1000}}
        self.assertEqual(discount_cents(order, customers), 100)

    def test_discount_rounds_to_nearest_cent(self):
        # 1099 * 1000 / 10000 = 109.9 -> 110 (nearest cent)
        self.assertEqual(
            discount_cents({"customer_id": "c", "subtotal_cents": 1099}, {"c": {"discount_bps": 1000}}),
            110,
        )
        # 1005 * 1000 / 10000 = 100.5 -> 101 (half rounds up)
        self.assertEqual(
            discount_cents({"customer_id": "c", "subtotal_cents": 1005}, {"c": {"discount_bps": 1000}}),
            101,
        )
        # 1004 * 1000 / 10000 = 100.4 -> 100
        self.assertEqual(
            discount_cents({"customer_id": "c", "subtotal_cents": 1004}, {"c": {"discount_bps": 1000}}),
            100,
        )

    def test_total_is_subtotal_minus_discount(self):
        order = {"customer_id": "c", "subtotal_cents": 2000}
        customers = {"c": {"discount_bps": 1250}}
        self.assertEqual(net_cents(order, customers), 1750)

    def test_zero_rate_has_no_discount(self):
        self.assertEqual(
            discount_cents({"customer_id": "c", "subtotal_cents": 1234}, {"c": {"discount_bps": 0}}),
            0,
        )


class SelectionAndSortTests(unittest.TestCase):
    def test_only_paid_orders_are_kept(self):
        orders = [
            {"order_id": "a", "status": "paid", "created_at": "2025-01-01T00:00:00Z"},
            {"order_id": "b", "status": "pending", "created_at": "2025-01-02T00:00:00Z"},
            {"order_id": "c", "status": "refunded", "created_at": "2025-01-03T00:00:00Z"},
        ]
        self.assertEqual([o["order_id"] for o in paid_orders(orders)], ["a"])

    def test_newest_first_with_input_order_for_equal_timestamps(self):
        orders = [
            {"order_id": "first", "status": "paid", "created_at": "2025-01-02T10:00:00Z"},
            {"order_id": "old", "status": "paid", "created_at": "2025-01-01T09:00:00Z"},
            {"order_id": "second", "status": "paid", "created_at": "2025-01-02T10:00:00Z"},
        ]
        self.assertEqual(
            [o["order_id"] for o in paid_orders(orders)], ["first", "second", "old"]
        )

    def test_timestamps_compare_as_moments_across_offsets(self):
        orders = [
            # 09:00Z == 10:00+01:00, so these two are tied and keep input order
            {"order_id": "z", "status": "paid", "created_at": "2025-01-02T09:00:00Z"},
            {"order_id": "plus", "status": "paid", "created_at": "2025-01-02T10:00:00+01:00"},
            {"order_id": "earlier", "status": "paid", "created_at": "2025-01-02T08:00:00Z"},
        ]
        self.assertEqual(
            [o["order_id"] for o in paid_orders(orders)], ["z", "plus", "earlier"]
        )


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
                reader = csv.DictReader(stream)
                self.assertEqual(reader.fieldnames, [
                    "order_id",
                    "customer_id",
                    "status",
                    "subtotal_cents",
                    "discount_cents",
                    "total_cents",
                ])
                rows = list(reader)
            self.assertEqual([row["order_id"] for row in rows], ["o-103", "o-102", "o-105"])
            self.assertEqual([row["status"] for row in rows], ["paid", "paid", "paid"])
            self.assertEqual(
                [(r["discount_cents"], r["total_cents"]) for r in rows],
                [("110", "989"), ("0", "1000"), ("200", "1800")],
            )

    def test_output_dir_is_created_when_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "a" / "b"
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
            self.assertTrue((output / "orders.csv").is_file())

    def test_reports_are_written_alongside_csv(self):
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
            self.assertTrue((output / "orders.csv").is_file())
            with (output / "orders.csv").open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            with (output / "customer_totals.json").open(encoding="utf-8") as stream:
                totals = json.load(stream)
            with (output / "status_counts.json").open(encoding="utf-8") as stream:
                statuses = json.load(stream)

            # Totals must be derived from exactly the CSV rows.
            expected_totals = {}
            for row in rows:
                entry = expected_totals.setdefault(
                    row["customer_id"], {"order_count": 0, "net_total_cents": 0}
                )
                entry["order_count"] += 1
                entry["net_total_cents"] += int(row["total_cents"])
            self.assertEqual(totals, expected_totals)
            self.assertEqual(
                totals,
                {
                    "c-10": {"order_count": 2, "net_total_cents": 2789},
                    "c-20": {"order_count": 1, "net_total_cents": 1000},
                },
            )

            # Status counts must match the statuses present in the CSV.
            expected_statuses = {}
            for row in rows:
                expected_statuses[row["status"]] = expected_statuses.get(row["status"], 0) + 1
            self.assertEqual(statuses, expected_statuses)
            self.assertEqual(statuses, {"paid": 3})


class ReportBuilderTests(unittest.TestCase):
    def test_customer_totals_include_only_customers_present_and_zero_discount(self):
        rows = [
            {"customer_id": "c-1", "status": "paid", "total_cents": 900},
            {"customer_id": "c-1", "status": "paid", "total_cents": 100},
            {"customer_id": "c-2", "status": "paid", "total_cents": 500},
        ]
        self.assertEqual(
            build_customer_totals(rows),
            {
                "c-1": {"order_count": 2, "net_total_cents": 1000},
                "c-2": {"order_count": 1, "net_total_cents": 500},
            },
        )

    def test_status_counts_track_each_status_present(self):
        rows = [
            {"status": "paid"},
            {"status": "paid"},
            {"status": "shipped"},
        ]
        self.assertEqual(build_status_counts(rows), {"paid": 2, "shipped": 1})

    def test_empty_rows_produce_empty_reports(self):
        self.assertEqual(build_customer_totals([]), {})
        self.assertEqual(build_status_counts([]), {})


if __name__ == "__main__":
    unittest.main()
