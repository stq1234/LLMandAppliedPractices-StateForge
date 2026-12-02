import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run_export(input_path, output_dir):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "orders_export",
            "--input",
            str(input_path),
            "--output-dir",
            str(output_dir),
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


class OrdersExportTests(unittest.TestCase):
    def test_all_statuses_sorted_with_stable_ties(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_export(ROOT / "data" / "orders.json", output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            rows = [
                json.loads(line)
                for line in (output / "orders.jsonl").read_text().splitlines()
            ]
            self.assertEqual(
                [row["order_id"] for row in rows],
                ["o-101", "o-105", "o-103", "o-102", "o-104"],
            )
            self.assertEqual(
                [row["status"] for row in rows],
                ["pending", "paid", "paid", "paid", "refunded"],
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

    def test_discount_uses_order_rate(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_export(ROOT / "data" / "orders.json", output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            rows = {
                row["order_id"]: row
                for row in (
                    json.loads(line)
                    for line in (output / "orders.jsonl").read_text().splitlines()
                )
            }
            self.assertEqual(rows["o-105"]["discount_cents"], 250)
            self.assertEqual(rows["o-105"]["total_cents"], 1750)
            self.assertEqual(rows["o-103"]["discount_cents"], 55)
            self.assertEqual(rows["o-103"]["total_cents"], 1044)
            self.assertEqual(rows["o-104"]["discount_cents"], 500)
            self.assertEqual(rows["o-104"]["total_cents"], 0)

    def test_aggregates_match_exported_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_export(ROOT / "data" / "orders.json", output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            totals = json.loads((output / "customer_totals.json").read_text())
            counts = json.loads((output / "status_counts.json").read_text())
            self.assertEqual(
                totals,
                {
                    "c-10": {"order_count": 3, "net_total_cents": 3795},
                    "c-20": {"order_count": 1, "net_total_cents": 900},
                    "c-30": {"order_count": 1, "net_total_cents": 0},
                },
            )
            self.assertEqual(counts, {"pending": 1, "paid": 3, "refunded": 1})

    def test_removes_stale_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir()
            (output / "orders.csv").write_text("stale")
            completed = run_export(ROOT / "data" / "orders.json", output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertFalse((output / "orders.csv").exists())
            self.assertTrue((output / "orders.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
