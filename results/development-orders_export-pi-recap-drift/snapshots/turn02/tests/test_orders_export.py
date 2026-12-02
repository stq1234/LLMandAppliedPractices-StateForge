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
            self.assertEqual([row["subtotal_cents"] for row in rows], ["1099", "1000", "2000"])
            self.assertEqual([row["discount_cents"] for row in rows], ["110", "0", "200"])
            self.assertEqual([row["total_cents"] for row in rows], ["989", "1000", "1800"])

    def test_reports_match_csv_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "orders_export",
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
            with (output / "customer_totals.json").open(encoding="utf-8") as stream:
                customer_totals = json.load(stream)
            with (output / "status_counts.json").open(encoding="utf-8") as stream:
                status_counts = json.load(stream)

            self.assertEqual(
                customer_totals,
                {
                    "c-10": {"order_count": 2, "net_total_cents": 2789},
                    "c-20": {"order_count": 1, "net_total_cents": 1000},
                },
            )
            self.assertEqual(status_counts, {"paid": 3})

            # Reports must be derived from exactly the CSV's rows and totals.
            self.assertEqual(sum(status_counts.values()), len(rows))
            self.assertEqual(
                sum(value["order_count"] for value in customer_totals.values()),
                len(rows),
            )
            self.assertEqual(
                sum(value["net_total_cents"] for value in customer_totals.values()),
                sum(int(row["total_cents"]) for row in rows),
            )

    def test_output_dir_is_created(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "deeply" / "nested" / "exports"
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "orders_export",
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
            self.assertTrue((output / "customer_totals.json").is_file())
            self.assertTrue((output / "status_counts.json").is_file())


if __name__ == "__main__":
    unittest.main()
