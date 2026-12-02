import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run_export(output):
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

    def test_reports_are_built_from_the_exported_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            with (output / "orders.csv").open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            with (output / "customer_totals.json").open(encoding="utf-8") as stream:
                customer_totals = json.load(stream)
            with (output / "status_counts.json").open(encoding="utf-8") as stream:
                status_counts = json.load(stream)

            expected_totals = {}
            expected_counts = {}
            for row in rows:
                entry = expected_totals.setdefault(
                    row["customer_id"], {"order_count": 0, "net_total_cents": 0}
                )
                entry["order_count"] += 1
                entry["net_total_cents"] += int(row["total_cents"])
                expected_counts[row["status"]] = expected_counts.get(row["status"], 0) + 1

            self.assertEqual(customer_totals, expected_totals)
            self.assertEqual(status_counts, expected_counts)
            self.assertEqual(
                customer_totals,
                {
                    "c-10": {"order_count": 2, "net_total_cents": 2789},
                    "c-20": {"order_count": 1, "net_total_cents": 1000},
                },
            )
            self.assertEqual(status_counts, {"paid": 3})


if __name__ == "__main__":
    unittest.main()
