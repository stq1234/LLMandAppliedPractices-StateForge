import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class OrdersExportSmokeTests(unittest.TestCase):
    def run_export(self, output):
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

    def test_paid_csv_is_sorted_newest_first(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            self.run_export(output)
            self.assertTrue((output / "orders.csv").is_file())
            with (output / "orders.csv").open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([row["order_id"] for row in rows], ["o-103", "o-102", "o-105"])
            self.assertEqual([row["status"] for row in rows], ["paid", "paid", "paid"])
            self.assertEqual(
                [(row["subtotal_cents"], row["discount_cents"], row["total_cents"]) for row in rows],
                [("1099", "110", "989"), ("1000", "0", "1000"), ("2000", "200", "1800")],
            )

    def test_reports_are_written_and_match_the_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "out"
            self.run_export(output)
            with (output / "orders.csv").open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            with (output / "customer_totals.json").open(encoding="utf-8") as stream:
                totals = json.load(stream)
            with (output / "status_counts.json").open(encoding="utf-8") as stream:
                counts = json.load(stream)

            expected_totals = {}
            expected_counts = {}
            for row in rows:
                entry = expected_totals.setdefault(
                    row["customer_id"], {"order_count": 0, "net_total_cents": 0}
                )
                entry["order_count"] += 1
                entry["net_total_cents"] += int(row["total_cents"])
                expected_counts[row["status"]] = expected_counts.get(row["status"], 0) + 1

            self.assertEqual(totals, expected_totals)
            self.assertEqual(counts, expected_counts)
            self.assertEqual(
                totals,
                {"c-10": {"order_count": 2, "net_total_cents": 2789},
                 "c-20": {"order_count": 1, "net_total_cents": 1000}},
            )
            self.assertEqual(counts, {"paid": 3})
            self.assertEqual(sum(counts.values()), len(rows))


if __name__ == "__main__":
    unittest.main()
