import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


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

            with (output / "customer_totals.json").open(encoding="utf-8") as stream:
                customer_totals = json.load(stream)
            self.assertEqual(
                customer_totals,
                {
                    "c-10": {"order_count": 2, "net_total_cents": 2789},
                    "c-20": {"order_count": 1, "net_total_cents": 1000},
                },
            )

            with (output / "status_counts.json").open(encoding="utf-8") as stream:
                status_counts = json.load(stream)
            self.assertEqual(status_counts, {"paid": 3})

            csv_net_total = sum(int(row["total_cents"]) for row in rows)
            self.assertEqual(
                csv_net_total,
                sum(item["net_total_cents"] for item in customer_totals.values()),
            )
            self.assertEqual(
                len(rows),
                sum(item["order_count"] for item in customer_totals.values()),
            )


if __name__ == "__main__":
    unittest.main()
