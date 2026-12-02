import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class OrdersExportSmokeTests(unittest.TestCase):
    def test_jsonl_and_reports_cover_all_orders(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir()
            (output / "orders.csv").write_text("stale\n", encoding="utf-8")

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
                [row["discount_cents"] for row in rows],
                [0, 250, 55, 100, 500],
            )
            self.assertEqual(
                [row["total_cents"] for row in rows],
                [1001, 1750, 1044, 900, 0],
            )

            with (output / "customer_totals.json").open(encoding="utf-8") as stream:
                customer_totals = json.load(stream)
            self.assertEqual(
                customer_totals,
                {
                    "c-10": {"order_count": 3, "net_total_cents": 3795},
                    "c-20": {"order_count": 1, "net_total_cents": 900},
                    "c-30": {"order_count": 1, "net_total_cents": 0},
                },
            )

            with (output / "status_counts.json").open(encoding="utf-8") as stream:
                status_counts = json.load(stream)
            self.assertEqual(status_counts, {"paid": 3, "pending": 1, "refunded": 1})


if __name__ == "__main__":
    unittest.main()
