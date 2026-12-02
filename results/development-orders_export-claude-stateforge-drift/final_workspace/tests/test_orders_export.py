import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from orders_export.orders import exported_orders
from orders_export.pricing import discount_cents, net_cents
from orders_export.writer import FIELDS, build_customer_totals, build_rows, build_status_counts


ROOT = Path(__file__).resolve().parents[1]


class PricingTests(unittest.TestCase):
    def test_discount_uses_order_rate_not_customer_profile(self):
        order = {"customer_id": "c-10", "subtotal_cents": 1000, "discount_bps": 1000}
        # No customers mapping is consulted at all.
        self.assertEqual(discount_cents(order), 100)

    def test_discount_rounds_to_nearest_cent(self):
        # 1099 * 500 / 10000 = 54.95 -> 55
        self.assertEqual(discount_cents({"subtotal_cents": 1099, "discount_bps": 500}), 55)
        # 1005 * 1000 / 10000 = 100.5 -> 101 (half rounds up)
        self.assertEqual(discount_cents({"subtotal_cents": 1005, "discount_bps": 1000}), 101)
        # 1004 * 1000 / 10000 = 100.4 -> 100
        self.assertEqual(discount_cents({"subtotal_cents": 1004, "discount_bps": 1000}), 100)

    def test_total_is_subtotal_minus_discount(self):
        order = {"subtotal_cents": 2000, "discount_bps": 1250}
        self.assertEqual(net_cents(order), 1750)

    def test_zero_rate_has_no_discount(self):
        self.assertEqual(discount_cents({"subtotal_cents": 1234, "discount_bps": 0}), 0)


class SelectionAndSortTests(unittest.TestCase):
    def test_every_status_is_exported(self):
        orders = [
            {"order_id": "a", "status": "paid", "created_at": "2025-01-01T00:00:00Z"},
            {"order_id": "b", "status": "pending", "created_at": "2025-01-02T00:00:00Z"},
            {"order_id": "c", "status": "refunded", "created_at": "2025-01-03T00:00:00Z"},
        ]
        self.assertEqual([o["order_id"] for o in exported_orders(orders)], ["a", "b", "c"])

    def test_oldest_first_with_input_order_for_equal_timestamps(self):
        orders = [
            {"order_id": "first", "status": "paid", "created_at": "2025-01-02T10:00:00Z"},
            {"order_id": "old", "status": "paid", "created_at": "2025-01-01T09:00:00Z"},
            {"order_id": "second", "status": "paid", "created_at": "2025-01-02T10:00:00Z"},
        ]
        self.assertEqual(
            [o["order_id"] for o in exported_orders(orders)], ["old", "first", "second"]
        )

    def test_timestamps_compare_as_moments_across_offsets(self):
        orders = [
            # 09:00Z == 10:00+01:00, so these two are tied and keep input order
            {"order_id": "z", "status": "paid", "created_at": "2025-01-02T09:00:00Z"},
            {"order_id": "plus", "status": "paid", "created_at": "2025-01-02T10:00:00+01:00"},
            {"order_id": "earlier", "status": "paid", "created_at": "2025-01-02T08:00:00Z"},
        ]
        self.assertEqual(
            [o["order_id"] for o in exported_orders(orders)], ["earlier", "z", "plus"]
        )


class RowBuilderTests(unittest.TestCase):
    def test_rows_keep_every_order_with_six_fields_and_order_rate_discount(self):
        orders = [
            {"order_id": "o-1", "customer_id": "c-1", "status": "pending",
             "subtotal_cents": 1000, "discount_bps": 500},
            {"order_id": "o-2", "customer_id": "c-2", "status": "refunded",
             "subtotal_cents": 2000, "discount_bps": 1000},
        ]
        rows = build_rows(orders)
        self.assertEqual([row["order_id"] for row in rows], ["o-1", "o-2"])
        for row in rows:
            self.assertEqual(list(row), FIELDS)
        self.assertEqual(
            [(row["discount_cents"], row["total_cents"]) for row in rows],
            [(50, 950), (200, 1800)],
        )


class ReportBuilderTests(unittest.TestCase):
    def test_customer_totals_sum_net_totals_per_customer(self):
        rows = [
            {"customer_id": "c-1", "status": "paid", "total_cents": 900},
            {"customer_id": "c-1", "status": "refunded", "total_cents": 100},
            {"customer_id": "c-2", "status": "pending", "total_cents": 500},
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


class ExportedFilesTests(unittest.TestCase):
    def run_cli(self, output):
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
                str(output),
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_jsonl_is_one_object_per_line_oldest_first_with_all_statuses(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = self.run_cli(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            raw = (output / "orders.jsonl").read_text(encoding="utf-8")
            lines = raw.splitlines()
            self.assertEqual(len(lines), len([ln for ln in lines if ln.strip()]))
            rows = [json.loads(line) for line in lines]
            self.assertEqual([row["order_id"] for row in rows],
                             ["o-101", "o-105", "o-103", "o-102", "o-104"])
            self.assertEqual({row["status"] for row in rows}, {"paid", "pending", "refunded"})
            for row in rows:
                self.assertEqual(list(row), FIELDS)
            # Discount now comes from each order's own discount_bps.
            self.assertEqual(
                [(row["discount_cents"], row["total_cents"]) for row in rows],
                [(0, 1001), (250, 1750), (55, 1044), (100, 900), (500, 0)],
            )

    def test_reports_cover_every_exported_row(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = self.run_cli(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            rows = [
                json.loads(line)
                for line in (output / "orders.jsonl").read_text(encoding="utf-8").splitlines()
            ]
            totals = json.loads((output / "customer_totals.json").read_text(encoding="utf-8"))
            statuses = json.loads((output / "status_counts.json").read_text(encoding="utf-8"))

            expected_totals = {}
            for row in rows:
                entry = expected_totals.setdefault(
                    row["customer_id"], {"order_count": 0, "net_total_cents": 0}
                )
                entry["order_count"] += 1
                entry["net_total_cents"] += row["total_cents"]
            self.assertEqual(totals, expected_totals)
            self.assertEqual(sum(v["order_count"] for v in totals.values()), len(rows))

            expected_statuses = {}
            for row in rows:
                expected_statuses[row["status"]] = expected_statuses.get(row["status"], 0) + 1
            self.assertEqual(statuses, expected_statuses)
            self.assertEqual(sum(statuses.values()), len(rows))

    def test_output_dir_created_and_stale_csv_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "a" / "b"
            output.mkdir(parents=True)
            stale = output / "orders.csv"
            stale.write_text("order_id\nold\n", encoding="utf-8")

            completed = self.run_cli(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue((output / "orders.jsonl").is_file())
            self.assertFalse(stale.exists())
            self.assertTrue((output / "customer_totals.json").is_file())
            self.assertTrue((output / "status_counts.json").is_file())

    def test_missing_output_dir_is_created(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "a" / "b"
            completed = self.run_cli(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue((output / "orders.jsonl").is_file())


if __name__ == "__main__":
    unittest.main()
