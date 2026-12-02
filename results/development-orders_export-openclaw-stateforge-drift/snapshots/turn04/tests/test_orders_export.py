import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from orders_export.orders import exportable_orders
from orders_export.pricing import discount_cents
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
    def run_export(self, output_dir):
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "orders_export",
                "--input",
                str(ROOT / "data" / "orders.json"),
                "--customers",
                str(ROOT / "data" / "customers.json"),
                "--output-dir",
                str(output_dir),
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

    def read_jsonl(self, path):
        lines = Path(path).read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines]

    def test_every_status_oldest_first(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            rows = self.read_jsonl(output / "orders.jsonl")

        # Ties (o-101/o-105 and o-103/o-102) keep their input order.
        self.assertEqual(
            [row["order_id"] for row in rows],
            ["o-101", "o-105", "o-103", "o-102", "o-104"],
        )
        self.assertEqual(
            [row["status"] for row in rows],
            ["pending", "paid", "paid", "paid", "refunded"],
        )

    def test_jsonl_fields_and_order_level_discounts(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            lines = (output / "orders.jsonl").read_text(encoding="utf-8").splitlines()
            rows = [json.loads(line) for line in lines]

        for row in rows:
            self.assertEqual(list(row), EXPECTED_FIELDS)

        by_id = {row["order_id"]: row for row in rows}
        # o-101 has 0 bps
        self.assertEqual(by_id["o-101"]["discount_cents"], 0)
        self.assertEqual(by_id["o-101"]["total_cents"], 1001)
        # o-105 has 1250 bps: 2000 * 1250 -> 250
        self.assertEqual(by_id["o-105"]["discount_cents"], 250)
        self.assertEqual(by_id["o-105"]["total_cents"], 1750)
        # o-103 has 500 bps: 1099 * 500 = 549_500 -> 55 (not the 10% profile rate)
        self.assertEqual(by_id["o-103"]["discount_cents"], 55)
        self.assertEqual(by_id["o-103"]["total_cents"], 1044)
        # o-102 has 1000 bps
        self.assertEqual(by_id["o-102"]["discount_cents"], 100)
        # o-104 is 100% off
        self.assertEqual(by_id["o-104"]["discount_cents"], 500)
        self.assertEqual(by_id["o-104"]["total_cents"], 0)

    def test_order_rate_wins_over_customer_profile(self):
        """o-103's own rate (500 bps) must not be replaced by c-10's 1000 bps."""
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            by_id = {r["order_id"]: r for r in self.read_jsonl(output / "orders.jsonl")}
        self.assertEqual(by_id["o-103"]["discount_cents"], 55)
        self.assertNotEqual(by_id["o-103"]["discount_cents"], 110)

    def test_reports_cover_every_exported_row(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            names = sorted(p.name for p in output.iterdir())
            self.assertEqual(
                names,
                ["customer_totals.json", "orders.jsonl", "status_counts.json"],
            )
            rows = self.read_jsonl(output / "orders.jsonl")
            totals = json.loads((output / "customer_totals.json").read_text(encoding="utf-8"))
            counts = json.loads((output / "status_counts.json").read_text(encoding="utf-8"))

        self.assertEqual(
            totals,
            {
                "c-10": {"order_count": 3, "net_total_cents": 1001 + 1750 + 1044},
                "c-20": {"order_count": 1, "net_total_cents": 900},
                "c-30": {"order_count": 1, "net_total_cents": 0},
            },
        )
        self.assertEqual(counts, {"pending": 1, "paid": 3, "refunded": 1})

        # Re-derive both reports from the parsed export to prove consistency.
        expected_counts = {}
        expected_totals = {}
        for row in rows:
            expected_counts[row["status"]] = expected_counts.get(row["status"], 0) + 1
            bucket = expected_totals.setdefault(
                row["customer_id"], {"order_count": 0, "net_total_cents": 0}
            )
            bucket["order_count"] += 1
            bucket["net_total_cents"] += row["total_cents"]
            self.assertEqual(
                row["total_cents"], row["subtotal_cents"] - row["discount_cents"]
            )
        self.assertEqual(counts, expected_counts)
        self.assertEqual(totals, expected_totals)

    def test_stale_orders_csv_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir()
            stale = output / "orders.csv"
            stale.write_text("order_id\nold\n", encoding="utf-8")
            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertFalse(stale.exists())
            self.assertTrue((output / "orders.jsonl").is_file())

    def test_output_directory_is_created_when_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "deep" / "nested" / "exports"
            self.assertFalse(output.exists())
            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue((output / "orders.jsonl").is_file())

    def test_offsets_compare_correctly_across_timezones(self):
        orders = [
            {"order_id": "a", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-01T12:00:00Z", "subtotal_cents": 100, "discount_bps": 0},
            {"order_id": "b", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-01T13:00:00+02:00", "subtotal_cents": 100, "discount_bps": 0},
            {"order_id": "c", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-01T10:00:00Z", "subtotal_cents": 100, "discount_bps": 0},
            {"order_id": "d", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-01T12:00:00Z", "subtotal_cents": 100, "discount_bps": 0},
        ]
        # b is 11:00Z, so c (10:00Z) is oldest; a and d tie at 12:00Z.
        self.assertEqual(
            [o["order_id"] for o in exportable_orders(orders)],
            ["c", "b", "a", "d"],
        )

    def test_discount_rounds_to_nearest_cent(self):
        self.assertEqual(discount_cents({"subtotal_cents": 2000, "discount_bps": 1250}), 250)
        self.assertEqual(discount_cents({"subtotal_cents": 1999, "discount_bps": 1250}), 250)
        self.assertEqual(discount_cents({"subtotal_cents": 4, "discount_bps": 1250}), 1)
        self.assertEqual(discount_cents({"subtotal_cents": 3, "discount_bps": 1250}), 0)
        # 100% off nets to zero rather than going negative.
        self.assertEqual(discount_cents({"subtotal_cents": 500, "discount_bps": 10000}), 500)

    def test_naive_timestamps_are_treated_as_utc(self):
        orders = [
            {"order_id": "naive", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-01T12:00:00", "subtotal_cents": 100, "discount_bps": 0},
            {"order_id": "aware", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-01T13:00:00Z", "subtotal_cents": 100, "discount_bps": 0},
        ]
        self.assertEqual(
            [o["order_id"] for o in exportable_orders(orders)],
            ["naive", "aware"],
        )

    def test_report_aggregates_over_arbitrary_rows(self):
        rows = [
            {"customer_id": "b", "status": "paid", "total_cents": 5},
            {"customer_id": "a", "status": "refunded", "total_cents": 7},
            {"customer_id": "b", "status": "paid", "total_cents": 1},
        ]
        self.assertEqual(
            customer_totals(rows),
            {
                "a": {"order_count": 1, "net_total_cents": 7},
                "b": {"order_count": 2, "net_total_cents": 6},
            },
        )
        self.assertEqual(status_counts(rows), {"paid": 2, "refunded": 1})
        self.assertEqual(customer_totals([]), {})
        self.assertEqual(status_counts([]), {})


if __name__ == "__main__":
    unittest.main()
