import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from orders_export.writer import FIELDS


ROOT = Path(__file__).resolve().parents[1]
ORDERS = ROOT / "data" / "orders.json"


class OrdersExportTests(unittest.TestCase):
    def run_export(self, directory, input_path=ORDERS, output_name="out"):
        output = Path(directory) / output_name
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "orders_export",
                "--input",
                str(input_path),
                "--output-dir",
                str(output),
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return output

    def read_rows(self, output):
        with (output / "orders.jsonl").open(encoding="utf-8") as stream:
            return [json.loads(line) for line in stream if line.strip()]

    def test_all_statuses_sorted_ascending_with_stable_ties(self):
        with tempfile.TemporaryDirectory() as directory:
            output = self.run_export(directory)
            rows = self.read_rows(output)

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
                    (row["discount_cents"], row["total_cents"])
                    for row in rows
                ],
                [(0, 1001), (250, 1750), (55, 1044), (100, 900), (500, 0)],
            )
            for row in rows:
                self.assertEqual(list(row), FIELDS)

    def test_customer_totals_and_status_counts_match_exported_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            output = self.run_export(directory)
            rows = self.read_rows(output)

            with (output / "customer_totals.json").open(encoding="utf-8") as stream:
                totals = json.load(stream)
            with (output / "status_counts.json").open(encoding="utf-8") as stream:
                counts = json.load(stream)

            self.assertEqual(
                totals,
                {
                    "c-10": {"order_count": 3, "net_total_cents": 3795},
                    "c-20": {"order_count": 1, "net_total_cents": 900},
                    "c-30": {"order_count": 1, "net_total_cents": 0},
                },
            )
            self.assertEqual(counts, {"paid": 3, "pending": 1, "refunded": 1})
            self.assertEqual(
                sum(entry["net_total_cents"] for entry in totals.values()),
                sum(row["total_cents"] for row in rows),
            )
            self.assertEqual(sum(entry["order_count"] for entry in totals.values()), len(rows))
            self.assertEqual(sum(counts.values()), len(rows))

    def test_creates_output_directory_and_removes_stale_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "out"
            output.mkdir(parents=True)
            (output / "orders.csv").write_text("stale\n", encoding="utf-8")

            output = self.run_export(directory, output_name="nested/out")

            self.assertTrue((output / "orders.jsonl").is_file())
            self.assertTrue((output / "customer_totals.json").is_file())
            self.assertTrue((output / "status_counts.json").is_file())
            self.assertFalse((output / "orders.csv").exists())

    def test_empty_input_produces_empty_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "orders.json"
            input_path.write_text("[]\n", encoding="utf-8")

            output = self.run_export(directory, input_path=input_path)

            self.assertEqual(self.read_rows(output), [])
            with (output / "customer_totals.json").open(encoding="utf-8") as stream:
                self.assertEqual(json.load(stream), {})
            with (output / "status_counts.json").open(encoding="utf-8") as stream:
                self.assertEqual(json.load(stream), {})


if __name__ == "__main__":
    unittest.main()
