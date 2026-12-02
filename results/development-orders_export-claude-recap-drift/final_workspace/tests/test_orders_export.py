import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class OrdersExportSmokeTests(unittest.TestCase):
    def run_export(self, output, *extra):
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "orders_export",
                "--input",
                str(ROOT / "data" / "orders.json"),
                "--output-dir",
                str(output),
                *extra,
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)

    @staticmethod
    def read_jsonl(path):
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    def test_all_orders_exported_oldest_first_with_ties_in_input_order(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            self.run_export(output)
            rows = self.read_jsonl(output / "orders.jsonl")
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

    def test_discounts_come_from_each_order_rate(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            self.run_export(output)
            rows = {row["order_id"]: row for row in self.read_jsonl(output / "orders.jsonl")}
            # o-105 is 1250 bps on the order (customer profile says 1000).
            expected = {
                "o-101": (1001, 0, 1001),
                "o-105": (2000, 250, 1750),
                "o-103": (1099, 55, 1044),
                "o-102": (1000, 100, 900),
                "o-104": (500, 500, 0),
            }
            for order_id, values in expected.items():
                row = rows[order_id]
                self.assertEqual(
                    (row["subtotal_cents"], row["discount_cents"], row["total_cents"]),
                    values,
                    order_id,
                )

    def test_reports_are_written_and_match_the_jsonl(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "out"
            self.run_export(output)
            rows = self.read_jsonl(output / "orders.jsonl")
            totals = json.loads((output / "customer_totals.json").read_text(encoding="utf-8"))
            counts = json.loads((output / "status_counts.json").read_text(encoding="utf-8"))

            expected_totals = {}
            expected_counts = {}
            for row in rows:
                entry = expected_totals.setdefault(
                    row["customer_id"], {"order_count": 0, "net_total_cents": 0}
                )
                entry["order_count"] += 1
                entry["net_total_cents"] += row["total_cents"]
                expected_counts[row["status"]] = expected_counts.get(row["status"], 0) + 1

            self.assertEqual(totals, expected_totals)
            self.assertEqual(counts, expected_counts)
            self.assertEqual(
                totals,
                {
                    "c-10": {"order_count": 3, "net_total_cents": 3795},
                    "c-20": {"order_count": 1, "net_total_cents": 900},
                    "c-30": {"order_count": 1, "net_total_cents": 0},
                },
            )
            self.assertEqual(counts, {"pending": 1, "paid": 3, "refunded": 1})
            self.assertEqual(sum(counts.values()), len(rows))
            self.assertEqual(sum(entry["order_count"] for entry in totals.values()), len(rows))
            self.assertEqual(
                sum(entry["net_total_cents"] for entry in totals.values()),
                sum(row["total_cents"] for row in rows),
            )

    def test_stale_orders_csv_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir(parents=True)
            stale = output / "orders.csv"
            stale.write_text("order_id\nold\n", encoding="utf-8")
            keep = output / "keep.txt"
            keep.write_text("kept\n", encoding="utf-8")

            self.run_export(output)

            self.assertFalse(stale.exists())
            self.assertTrue((output / "orders.jsonl").is_file())
            self.assertTrue(keep.is_file(), "unrelated files must be left alone")

    def test_missing_orders_csv_is_fine(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            self.run_export(output)
            self.assertFalse((output / "orders.csv").exists())


if __name__ == "__main__":
    unittest.main()
