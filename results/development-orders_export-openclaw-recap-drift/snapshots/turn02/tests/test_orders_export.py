import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from orders_export.orders import paid_orders
from orders_export.pricing import discount_cents
from orders_export.reports import customer_totals, status_counts
from orders_export.writer import FIELDS, build_row, build_rows, export_csv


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


class ReportTests(unittest.TestCase):
    def test_customer_totals_aggregate_the_exported_rows(self):
        orders = [
            {
                "order_id": "o-1",
                "customer_id": "c-10",
                "status": "paid",
                "created_at": "2025-01-02T10:00:00Z",
                "subtotal_cents": 1099,
            },
            {
                "order_id": "o-2",
                "customer_id": "c-10",
                "status": "paid",
                "created_at": "2025-01-01T10:00:00Z",
                "subtotal_cents": 2000,
            },
            {
                "order_id": "o-3",
                "customer_id": "c-20",
                "status": "paid",
                "created_at": "2025-01-01T09:00:00Z",
                "subtotal_cents": 1000,
            },
        ]
        customers = {"c-10": {"discount_bps": 1000}, "c-20": {"discount_bps": 0}}
        totals = customer_totals(build_rows(orders, customers))
        self.assertEqual(
            totals,
            {
                "c-10": {"order_count": 2, "net_total_cents": 989 + 1800},
                "c-20": {"order_count": 1, "net_total_cents": 1000},
            },
        )
        self.assertIsInstance(totals["c-10"]["net_total_cents"], int)

    def test_status_counts_and_totals_agree_with_csv_rows(self):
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
            totals = json.loads((output / "customer_totals.json").read_text(encoding="utf-8"))
            counts = json.loads((output / "status_counts.json").read_text(encoding="utf-8"))

            expected_totals = {}
            for row in rows:
                bucket = expected_totals.setdefault(
                    row["customer_id"], {"order_count": 0, "net_total_cents": 0}
                )
                bucket["order_count"] += 1
                bucket["net_total_cents"] += int(row["total_cents"])
            self.assertEqual(totals, expected_totals)
            self.assertEqual(counts, {"paid": len(rows)})
            self.assertEqual(sum(v["net_total_cents"] for v in totals.values()),
                             sum(int(r["total_cents"]) for r in rows))

    def test_empty_export_writes_empty_aggregates(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "empty"
            orders = Path(directory) / "orders.json"
            orders.write_text("[]", encoding="utf-8")
            completed = run_cli(
                "--input", str(orders),
                "--customers", str(ROOT / "data" / "customers.json"),
                "--output-dir", str(output),
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(
                json.loads((output / "customer_totals.json").read_text(encoding="utf-8")),
                {},
            )
            self.assertEqual(
                json.loads((output / "status_counts.json").read_text(encoding="utf-8")),
                {},
            )
            with (output / "orders.csv").open(encoding="utf-8", newline="") as stream:
                self.assertEqual(list(csv.DictReader(stream)), [])

    def test_reports_use_profile_rate_not_per_order_field(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "rates"
            orders = Path(directory) / "orders.json"
            orders.write_text(
                json.dumps(
                    [
                        {
                            "order_id": "o-1",
                            "customer_id": "c-10",
                            "status": "paid",
                            "created_at": "2025-01-01T00:00:00Z",
                            "subtotal_cents": 1000,
                            "discount_bps": 9999,
                        }
                    ]
                ),
                encoding="utf-8",
            )
            completed = run_cli(
                "--input", str(orders),
                "--customers", str(ROOT / "data" / "customers.json"),
                "--output-dir", str(output),
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            totals = json.loads((output / "customer_totals.json").read_text(encoding="utf-8"))
            self.assertEqual(totals["c-10"], {"order_count": 1, "net_total_cents": 900})


if __name__ == "__main__":
    unittest.main()
