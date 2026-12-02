import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from orders_export.orders import sorted_orders
from orders_export.pricing import discount_cents


ROOT = Path(__file__).resolve().parents[1]


class OrdersExportSmokeTests(unittest.TestCase):
    def run_export(self, *extra_args):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        output = Path(directory.name) / "nested" / "out"
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "orders_export",
                "--input",
                str(ROOT / "data" / "orders.json"),
                "--output-dir",
                str(output),
                *extra_args,
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return output

    def test_exported_rows_are_oldest_first_and_include_every_status(self):
        output = self.run_export(
            "--customers", str(ROOT / "data" / "customers.json")
        )

        self.assertFalse((output / "orders.csv").exists())
        with (output / "orders.jsonl").open(encoding="utf-8") as stream:
            rows = [json.loads(line) for line in stream if line.strip()]

        self.assertEqual(
            [row["order_id"] for row in rows],
            ["o-101", "o-105", "o-103", "o-102", "o-104"],
        )
        self.assertEqual(
            [row["status"] for row in rows],
            ["pending", "paid", "paid", "paid", "refunded"],
        )
        self.assertEqual(
            [
                (
                    row["order_id"],
                    row["customer_id"],
                    row["status"],
                    row["subtotal_cents"],
                    row["discount_cents"],
                    row["total_cents"],
                )
                for row in rows
            ],
            [
                ("o-101", "c-10", "pending", 1001, 0, 1001),
                ("o-105", "c-10", "paid", 2000, 250, 1750),
                ("o-103", "c-10", "paid", 1099, 55, 1044),
                ("o-102", "c-20", "paid", 1000, 100, 900),
                ("o-104", "c-30", "refunded", 500, 500, 0),
            ],
        )
        self.assertEqual(
            list(rows[0]),
            [
                "order_id",
                "customer_id",
                "status",
                "subtotal_cents",
                "discount_cents",
                "total_cents",
            ],
        )

        with (output / "customer_totals.json").open(encoding="utf-8") as stream:
            totals = json.load(stream)
        self.assertEqual(
            totals,
            {
                "c-10": {"order_count": 3, "net_total_cents": 3795},
                "c-20": {"order_count": 1, "net_total_cents": 900},
                "c-30": {"order_count": 1, "net_total_cents": 0},
            },
        )

        with (output / "status_counts.json").open(encoding="utf-8") as stream:
            counts = json.load(stream)
        self.assertEqual(counts, {"paid": 3, "pending": 1, "refunded": 1})

    def test_stale_csv_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir()
            stale = output / "orders.csv"
            stale.write_text("order_id\nold\n", encoding="utf-8")

            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "orders_export",
                    "--input",
                    str(ROOT / "data" / "orders.json"),
                    "--output-dir",
                    str(output),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertFalse(stale.exists())
            self.assertTrue((output / "orders.jsonl").exists())

    def test_customers_file_is_not_required(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            orders_path = root / "orders.json"
            orders_path.write_text(
                json.dumps(
                    [
                        {
                            "order_id": "o-1",
                            "customer_id": "c-1",
                            "status": "paid",
                            "created_at": "2025-01-01T00:00:00Z",
                            "subtotal_cents": 1000,
                            "discount_bps": 1000,
                        }
                    ]
                ),
                encoding="utf-8",
            )
            output = root / "out"
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "orders_export",
                    "--input",
                    str(orders_path),
                    "--output-dir",
                    str(output),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue((output / "orders.jsonl").exists())

    def test_equal_timestamps_keep_input_order(self):
        orders = [
            {"order_id": "first", "status": "paid", "created_at": "2025-01-02T10:00:00Z"},
            {"order_id": "second", "status": "pending", "created_at": "2025-01-02T10:00:00Z"},
            {"order_id": "third", "status": "refunded", "created_at": "2025-01-02T10:00:00Z"},
        ]
        self.assertEqual(
            [o["order_id"] for o in sorted_orders(orders)],
            ["first", "second", "third"],
        )

    def test_timestamps_are_compared_by_instant(self):
        orders = [
            {"order_id": "later", "status": "paid", "created_at": "2025-01-02T10:00:00Z"},
            {"order_id": "earlier", "status": "paid", "created_at": "2025-01-02T09:00:00+00:00"},
        ]
        self.assertEqual(
            [o["order_id"] for o in sorted_orders(orders)],
            ["earlier", "later"],
        )

    def test_discount_uses_the_orders_own_rate(self):
        order = {"subtotal_cents": 1000, "discount_bps": 1000}
        profile = {"discount_bps": 0}
        self.assertEqual(discount_cents(order, profile), 100)

    def test_discount_rounds_to_nearest_cent(self):
        self.assertEqual(discount_cents({"subtotal_cents": 5, "discount_bps": 1000}), 1)
        self.assertEqual(discount_cents({"subtotal_cents": 4, "discount_bps": 1000}), 0)


if __name__ == "__main__":
    unittest.main()
