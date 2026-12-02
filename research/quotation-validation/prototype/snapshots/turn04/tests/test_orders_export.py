import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class OrdersExportSmokeTests(unittest.TestCase):
    def run_export(self, output):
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

    def read_rows(self, output):
        lines = (output / "orders.jsonl").read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines]

    def test_all_orders_are_exported_oldest_first(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            rows = self.read_rows(output)
            self.assertEqual(
                [row["order_id"] for row in rows],
                ["o-101", "o-105", "o-103", "o-102", "o-104"],
            )
            self.assertEqual(
                [row["status"] for row in rows],
                ["pending", "paid", "paid", "paid", "refunded"],
            )
            self.assertFalse((output / "orders.csv").exists())

    def test_discounts_use_order_rate(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            rows = {row["order_id"]: row for row in self.read_rows(output)}
            self.assertEqual(rows["o-103"]["discount_cents"], 55)
            self.assertEqual(rows["o-103"]["total_cents"], 1044)
            self.assertEqual(rows["o-105"]["discount_cents"], 250)
            self.assertEqual(rows["o-105"]["total_cents"], 1750)
            self.assertEqual(rows["o-104"]["discount_cents"], 500)
            self.assertEqual(rows["o-104"]["total_cents"], 0)

    def test_reports_are_derived_from_exported_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            rows = self.read_rows(output)

            expected_totals = {}
            expected_counts = {}
            for row in rows:
                totals = expected_totals.setdefault(
                    row["customer_id"], {"order_count": 0, "net_total_cents": 0}
                )
                totals["order_count"] += 1
                totals["net_total_cents"] += row["total_cents"]
                expected_counts[row["status"]] = expected_counts.get(row["status"], 0) + 1

            customer_totals = json.loads(
                (output / "customer_totals.json").read_text(encoding="utf-8")
            )
            status_counts = json.loads(
                (output / "status_counts.json").read_text(encoding="utf-8")
            )
            self.assertEqual(customer_totals, expected_totals)
            self.assertEqual(status_counts, expected_counts)
            self.assertEqual(
                customer_totals["c-10"], {"order_count": 3, "net_total_cents": 3795}
            )
            self.assertEqual(
                status_counts, {"pending": 1, "paid": 3, "refunded": 1}
            )

    def test_stale_orders_csv_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir()
            stale = output / "orders.csv"
            stale.write_text("old export\n", encoding="utf-8")
            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertFalse(stale.exists())


if __name__ == "__main__":
    unittest.main()
