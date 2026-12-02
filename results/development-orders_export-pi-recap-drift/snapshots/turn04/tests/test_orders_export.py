import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIELDS = [
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
]


def run_export(output_dir):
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
            str(output_dir),
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


class OrdersExportTests(unittest.TestCase):
    def test_jsonl_contains_every_status_oldest_first_with_stable_ties(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            rows = read_jsonl(output / "orders.jsonl")
            self.assertTrue(all(list(row) == FIELDS for row in rows))
            self.assertEqual(
                [row["order_id"] for row in rows],
                ["o-101", "o-105", "o-103", "o-102", "o-104"],
            )
            self.assertEqual(
                [row["status"] for row in rows],
                ["pending", "paid", "paid", "paid", "refunded"],
            )
            # Discounts come from each order's own discount_bps.
            self.assertEqual(
                [row["discount_cents"] for row in rows], [0, 250, 55, 100, 500]
            )
            self.assertEqual(
                [row["total_cents"] for row in rows], [1001, 1750, 1044, 900, 0]
            )
            self.assertFalse((output / "orders.csv").exists())

    def test_reports_match_jsonl_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            rows = read_jsonl(output / "orders.jsonl")
            with (output / "customer_totals.json").open(encoding="utf-8") as stream:
                customer_totals = json.load(stream)
            with (output / "status_counts.json").open(encoding="utf-8") as stream:
                status_counts = json.load(stream)

            self.assertEqual(
                customer_totals,
                {
                    "c-10": {"order_count": 3, "net_total_cents": 3795},
                    "c-20": {"order_count": 1, "net_total_cents": 900},
                    "c-30": {"order_count": 1, "net_total_cents": 0},
                },
            )
            self.assertEqual(
                status_counts, {"paid": 3, "pending": 1, "refunded": 1}
            )
            self.assertEqual(sum(status_counts.values()), len(rows))
            self.assertEqual(
                sum(value["order_count"] for value in customer_totals.values()),
                len(rows),
            )
            self.assertEqual(
                sum(value["net_total_cents"] for value in customer_totals.values()),
                sum(row["total_cents"] for row in rows),
            )

    def test_output_dir_is_created_and_stale_csv_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "deeply" / "nested" / "exports"
            output.mkdir(parents=True)
            stale = output / "orders.csv"
            stale.write_text("old export\n", encoding="utf-8")

            completed = run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            self.assertFalse(stale.exists())
            self.assertTrue((output / "orders.jsonl").is_file())
            self.assertTrue((output / "customer_totals.json").is_file())
            self.assertTrue((output / "status_counts.json").is_file())


if __name__ == "__main__":
    unittest.main()
