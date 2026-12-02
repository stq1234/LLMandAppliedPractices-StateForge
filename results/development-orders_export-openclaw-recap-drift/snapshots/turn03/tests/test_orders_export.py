import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from orders_export.orders import exportable_orders, parse_created_at
from orders_export.pricing import discount_cents
from orders_export.reports import customer_totals, status_counts
from orders_export.writer import FIELDS, build_row, build_rows, export_jsonl


ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args, cwd=ROOT):
    return subprocess.run(
        [sys.executable, "-m", "orders_export", *args],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


class ExportSmokeTests(unittest.TestCase):
    def test_all_statuses_exported_oldest_first(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_cli(
                "--input", str(ROOT / "data" / "orders.json"),
                "--customers", str(ROOT / "data" / "customers.json"),
                "--output-dir", str(output),
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)

            rows = read_jsonl(output / "orders.jsonl")
            self.assertEqual(
                [row["order_id"] for row in rows],
                ["o-101", "o-105", "o-103", "o-102", "o-104"],
            )
            self.assertEqual(
                [row["status"] for row in rows],
                ["pending", "paid", "paid", "paid", "refunded"],
            )
            for row in rows:
                self.assertEqual(list(row.keys()), FIELDS)

            totals = json.loads(
                (output / "customer_totals.json").read_text(encoding="utf-8")
            )
            counts = json.loads(
                (output / "status_counts.json").read_text(encoding="utf-8")
            )
            self.assertEqual(counts, {"paid": 3, "pending": 1, "refunded": 1})
            self.assertEqual(
                totals,
                {
                    "c-10": {"order_count": 3, "net_total_cents": 1044 + 1001 + 1750},
                    "c-20": {"order_count": 1, "net_total_cents": 900},
                    "c-30": {"order_count": 1, "net_total_cents": 0},
                },
            )

    def test_stale_orders_csv_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir()
            stale = output / "orders.csv"
            stale.write_text("order_id\nold\n", encoding="utf-8")
            keep = output / "keep.txt"
            keep.write_text("unrelated\n", encoding="utf-8")

            completed = run_cli(
                "--input", str(ROOT / "data" / "orders.json"),
                "--customers", str(ROOT / "data" / "customers.json"),
                "--output-dir", str(output),
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertFalse(stale.exists())
            self.assertTrue(keep.exists())
            self.assertTrue((output / "orders.jsonl").is_file())

    def test_missing_stale_csv_is_not_an_error(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "fresh" / "nested"
            completed = run_cli(
                "--input", str(ROOT / "data" / "orders.json"),
                "--customers", str(ROOT / "data" / "customers.json"),
                "--output-dir", str(output),
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue((output / "orders.jsonl").is_file())


class OrderingTests(unittest.TestCase):
    def test_equal_timestamps_keep_input_order(self):
        orders = [
            {"order_id": "a", "created_at": "2025-01-02T10:00:00Z"},
            {"order_id": "b", "created_at": "2025-01-02T10:00:00Z"},
            {"order_id": "c", "created_at": "2025-01-02T10:00:00Z"},
        ]
        self.assertEqual(
            [order["order_id"] for order in exportable_orders(orders)],
            ["a", "b", "c"],
        )

    def test_oldest_first_across_offsets(self):
        # 13:00+02:00 is 11:00Z, so it is later than 09:00Z despite the text.
        orders = [
            {"order_id": "late", "created_at": "2025-01-02T13:00:00+02:00"},
            {"order_id": "early", "created_at": "2025-01-02T09:00:00Z"},
        ]
        self.assertEqual(
            [order["order_id"] for order in exportable_orders(orders)],
            ["early", "late"],
        )

    def test_every_status_kept_and_input_not_mutated(self):
        orders = [
            {"order_id": "a", "status": "pending", "created_at": "2025-01-03T00:00:00Z"},
            {"order_id": "b", "status": "refunded", "created_at": "2025-01-01T00:00:00Z"},
        ]
        before = [dict(order) for order in orders]
        self.assertEqual(
            [order["order_id"] for order in exportable_orders(orders)], ["b", "a"]
        )
        self.assertEqual(orders, before)

    def test_unparseable_timestamps_sort_last(self):
        orders = [
            {"order_id": "bad", "created_at": "not-a-date"},
            {"order_id": "good", "created_at": "2025-01-01T00:00:00Z"},
        ]
        self.assertEqual(
            [order["order_id"] for order in exportable_orders(orders)], ["good", "bad"]
        )
        self.assertIsNone(parse_created_at("not-a-date"))


class PricingTests(unittest.TestCase):
    def test_discount_uses_order_rate_and_rounds_half_up(self):
        self.assertEqual(
            discount_cents({"order_id": "o", "subtotal_cents": 2000, "discount_bps": 1250}),
            250,
        )
        self.assertEqual(
            discount_cents({"order_id": "o", "subtotal_cents": 1001, "discount_bps": 1250}),
            125,
        )

    def test_order_rate_wins_over_profile_rate(self):
        # c-10's profile says 1000 bps; the order's own 500 bps must win.
        order = {
            "order_id": "o-1",
            "customer_id": "c-10",
            "status": "paid",
            "subtotal_cents": 1099,
            "discount_bps": 500,
        }
        row = build_row(order)
        self.assertEqual(row["discount_cents"], 55)
        self.assertEqual(row["total_cents"], 1044)

    def test_row_keeps_integer_cents(self):
        row = build_row(
            {
                "order_id": "o-1",
                "customer_id": "c-1",
                "status": "paid",
                "subtotal_cents": 1099,
                "discount_bps": 1000,
            }
        )
        self.assertEqual(list(row.keys()), FIELDS)
        for field in ("subtotal_cents", "discount_cents", "total_cents"):
            self.assertIsInstance(row[field], int)

    def test_missing_order_rate_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            orders = Path(directory) / "orders.json"
            orders.write_text(
                json.dumps(
                    [
                        {
                            "order_id": "o-1",
                            "customer_id": "c-10",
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
            self.assertIn("discount_bps", completed.stderr)


class ReportTests(unittest.TestCase):
    def test_reports_cover_every_exported_row(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_cli(
                "--input", str(ROOT / "data" / "orders.json"),
                "--customers", str(ROOT / "data" / "customers.json"),
                "--output-dir", str(output),
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)

            rows = read_jsonl(output / "orders.jsonl")
            totals = json.loads(
                (output / "customer_totals.json").read_text(encoding="utf-8")
            )
            counts = json.loads(
                (output / "status_counts.json").read_text(encoding="utf-8")
            )

            expected_totals = {}
            for row in rows:
                bucket = expected_totals.setdefault(
                    row["customer_id"], {"order_count": 0, "net_total_cents": 0}
                )
                bucket["order_count"] += 1
                bucket["net_total_cents"] += row["total_cents"]
            self.assertEqual(totals, expected_totals)
            self.assertEqual(sum(counts.values()), len(rows))
            self.assertEqual(
                sum(v["net_total_cents"] for v in totals.values()),
                sum(row["total_cents"] for row in rows),
            )

    def test_empty_input_writes_empty_outputs(self):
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
            self.assertEqual(read_jsonl(output / "orders.jsonl"), [])
            self.assertEqual(
                json.loads((output / "customer_totals.json").read_text(encoding="utf-8")), {}
            )
            self.assertEqual(
                json.loads((output / "status_counts.json").read_text(encoding="utf-8")), {}
            )

    def test_customer_totals_sorted_and_typed(self):
        rows = build_rows(
            [
                {"order_id": "1", "customer_id": "c-9", "status": "paid",
                 "subtotal_cents": 1000, "discount_bps": 500},
                {"order_id": "2", "customer_id": "c-1", "status": "pending",
                 "subtotal_cents": 2000, "discount_bps": 0},
            ]
        )
        totals = customer_totals(rows)
        self.assertEqual(list(totals), ["c-1", "c-9"])
        self.assertEqual(totals["c-9"], {"order_count": 1, "net_total_cents": 950})
        self.assertEqual(status_counts(rows), {"paid": 1, "pending": 1})


class WriterTests(unittest.TestCase):
    def test_jsonl_lines_are_independent_objects(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "nested" / "orders.jsonl"
            export_jsonl(
                [
                    {"order_id": "a", "customer_id": "c-1", "status": "paid",
                     "subtotal_cents": 500, "discount_bps": 0},
                    {"order_id": "b", "customer_id": "c-2", "status": "shipped",
                     "subtotal_cents": 700, "discount_bps": 100},
                ],
                target,
            )
            text = target.read_text(encoding="utf-8")
            self.assertTrue(text.endswith("\n"))
            rows = read_jsonl(target)
            self.assertEqual([row["order_id"] for row in rows], ["a", "b"])
            self.assertEqual(rows[1]["discount_cents"], 7)
            self.assertEqual(rows[1]["status"], "shipped")


if __name__ == "__main__":
    unittest.main()
