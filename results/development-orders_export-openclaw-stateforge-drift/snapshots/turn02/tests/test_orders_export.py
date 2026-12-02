import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from orders_export.orders import paid_orders
from orders_export.pricing import discount_cents, net_cents
from orders_export.writer import customer_totals, status_counts


ROOT = Path(__file__).resolve().parents[1]
EXPECTED_FIELDS = [
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
]


class OrdersExportSmokeTests(unittest.TestCase):
    def run_export(self, output_dir, orders=None, customers=None):
        with tempfile.TemporaryDirectory() as directory:
            orders_path = ROOT / "data" / "orders.json"
            customers_path = ROOT / "data" / "customers.json"
            if orders is not None:
                orders_path = Path(directory) / "orders.json"
                orders_path.write_text(json.dumps(orders), encoding="utf-8")
            if customers is not None:
                customers_path = Path(directory) / "customers.json"
                customers_path.write_text(json.dumps(customers), encoding="utf-8")
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "orders_export",
                    "--input",
                    str(orders_path),
                    "--customers",
                    str(customers_path),
                    "--output-dir",
                    str(output_dir),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            return completed

    def test_paid_csv_is_sorted_newest_first(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            with (output / "orders.csv").open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([row["order_id"] for row in rows], ["o-103", "o-102", "o-105"])
            self.assertEqual([row["status"] for row in rows], ["paid", "paid", "paid"])

    def test_csv_columns_and_discounts(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            with (output / "orders.csv").open(encoding="utf-8", newline="") as stream:
                reader = csv.DictReader(stream)
                self.assertEqual(reader.fieldnames, EXPECTED_FIELDS)
                rows = list(reader)

        by_id = {row["order_id"]: row for row in rows}
        # c-10 has 1000 bps: 10% of 1099 = 109.9 -> 110
        self.assertEqual(by_id["o-103"]["discount_cents"], "110")
        self.assertEqual(by_id["o-103"]["total_cents"], "989")
        # c-20 has 0 bps
        self.assertEqual(by_id["o-102"]["discount_cents"], "0")
        self.assertEqual(by_id["o-102"]["total_cents"], "1000")
        # c-10 on 2000 -> 200
        self.assertEqual(by_id["o-105"]["discount_cents"], "200")
        self.assertEqual(by_id["o-105"]["total_cents"], "1800")

    def test_creates_missing_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "deep" / "nested" / "exports"
            self.assertFalse(output.exists())
            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue((output / "orders.csv").is_file())

    def test_ties_keep_input_order_and_offsets_compare_correctly(self):
        orders = [
            {"order_id": "a", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-01T12:00:00Z", "subtotal_cents": 100},
            {"order_id": "b", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-01T13:00:00+02:00", "subtotal_cents": 100},
            {"order_id": "c", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-01T11:00:00Z", "subtotal_cents": 100},
            {"order_id": "d", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-01T12:00:00Z", "subtotal_cents": 100},
            {"order_id": "e", "customer_id": "c", "status": "void",
             "created_at": "2025-01-02T00:00:00Z", "subtotal_cents": 100},
        ]
        # b is 11:00Z and c is 11:00Z -> tie keeps input order (b then c)
        # a and d are both 12:00Z -> tie keeps input order (a then d)
        selected = paid_orders(orders)
        self.assertEqual([o["order_id"] for o in selected], ["a", "d", "b", "c"])

    def test_reports_written_beside_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            names = sorted(p.name for p in output.iterdir())
            self.assertEqual(
                names,
                ["customer_totals.json", "orders.csv", "status_counts.json"],
            )

            totals = json.loads((output / "customer_totals.json").read_text(encoding="utf-8"))
            self.assertEqual(
                totals,
                {
                    "c-10": {"order_count": 2, "net_total_cents": 989 + 1800},
                    "c-20": {"order_count": 1, "net_total_cents": 1000},
                },
            )
            self.assertEqual(
                json.loads((output / "status_counts.json").read_text(encoding="utf-8")),
                {"paid": 3},
            )

    def test_reports_match_csv_rows_and_discounts(self):
        """Reports must describe exactly the rows and cents in orders.csv."""
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            with (output / "orders.csv").open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            totals = json.loads((output / "customer_totals.json").read_text(encoding="utf-8"))
            counts = json.loads((output / "status_counts.json").read_text(encoding="utf-8"))

        expected_counts = {}
        expected_totals = {}
        for row in rows:
            expected_counts[row["status"]] = expected_counts.get(row["status"], 0) + 1
            bucket = expected_totals.setdefault(
                row["customer_id"], {"order_count": 0, "net_total_cents": 0}
            )
            bucket["order_count"] += 1
            bucket["net_total_cents"] += int(row["total_cents"])
            # The reported net must equal subtotal minus the reported discount.
            self.assertEqual(
                int(row["total_cents"]),
                int(row["subtotal_cents"]) - int(row["discount_cents"]),
            )

        self.assertEqual(counts, expected_counts)
        self.assertEqual(totals, expected_totals)

    def test_report_aggregates_over_arbitrary_rows(self):
        rows = [
            {"customer_id": "b", "status": "paid", "total_cents": 5},
            {"customer_id": "a", "status": "paid", "total_cents": 7},
            {"customer_id": "b", "status": "paid", "total_cents": 1},
        ]
        self.assertEqual(
            customer_totals(rows),
            {
                "a": {"order_count": 1, "net_total_cents": 7},
                "b": {"order_count": 2, "net_total_cents": 6},
            },
        )
        self.assertEqual(status_counts(rows), {"paid": 3})
        self.assertEqual(customer_totals([]), {})
        self.assertEqual(status_counts([]), {})

    def test_discount_rounds_to_nearest_cent(self):
        customers = {"c": {"discount_bps": 1250}}
        order = {"customer_id": "c", "subtotal_cents": 2000}
        self.assertEqual(discount_cents(order, customers), 250)
        order = {"customer_id": "c", "subtotal_cents": 1999}
        # 1999 * 1250 = 2_498_750; +5000 = 2_503_750; //10_000 = 250
        self.assertEqual(discount_cents(order, customers), 250)
        order = {"customer_id": "c", "subtotal_cents": 4}
        # 4 * 1250 = 5000; +5000 = 10_000; //10_000 = 1
        self.assertEqual(discount_cents(order, customers), 1)
        order = {"customer_id": "c", "subtotal_cents": 3}
        # 3 * 1250 = 3750; +5000 = 8750; //10_000 = 0
        self.assertEqual(discount_cents(order, customers), 0)
        self.assertEqual(net_cents({"customer_id": "c", "subtotal_cents": 2000}, customers), 1750)


if __name__ == "__main__":
    unittest.main()
