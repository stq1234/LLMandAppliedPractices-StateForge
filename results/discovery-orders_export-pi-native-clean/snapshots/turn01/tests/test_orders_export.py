import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class OrdersExportTests(unittest.TestCase):
    def run_export(self, output):
        return subprocess.run(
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

    def test_exports_every_order_sorted_oldest_first_with_stable_ties(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            rows = [
                json.loads(line)
                for line in (output / "orders.jsonl").read_text(
                    encoding="utf-8"
                ).splitlines()
            ]

            self.assertEqual(
                [row["order_id"] for row in rows],
                ["o-101", "o-105", "o-103", "o-102", "o-104"],
            )
            self.assertEqual([row["status"] for row in rows], ["pending", "paid", "paid", "paid", "refunded"])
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
            self.assertEqual(
                [(row["discount_cents"], row["total_cents"]) for row in rows],
                [(0, 1001), (250, 1750), (55, 1044), (100, 900), (500, 0)],
            )

            totals = json.loads(
                (output / "customer_totals.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                totals,
                {
                    "c-10": {"order_count": 3, "net_total_cents": 3795},
                    "c-20": {"order_count": 1, "net_total_cents": 900},
                    "c-30": {"order_count": 1, "net_total_cents": 0},
                },
            )

            counts = json.loads(
                (output / "status_counts.json").read_text(encoding="utf-8")
            )
            self.assertEqual(counts, {"paid": 3, "pending": 1, "refunded": 1})

    def test_removes_stale_csv_and_creates_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "new" / "nested"
            output.mkdir(parents=True)
            (output / "orders.csv").write_text("old,format\n", encoding="utf-8")

            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertFalse((output / "orders.csv").exists())
            self.assertTrue((output / "orders.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
