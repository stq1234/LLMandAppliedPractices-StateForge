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


class OrdersExportTests(unittest.TestCase):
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

    def test_jsonl_and_reports_include_every_status(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "out"
            self.run_export(output)

            jsonl_path = output / "orders.jsonl"
            self.assertTrue(jsonl_path.is_file())
            self.assertFalse((output / "orders.csv").exists())
            text = jsonl_path.read_text(encoding="utf-8")
            self.assertTrue(text.endswith("\n"))
            records = [json.loads(line) for line in text.splitlines()]
            for record in records:
                self.assertEqual(list(record), FIELDS)

            self.assertEqual(
                [record["order_id"] for record in records],
                ["o-101", "o-105", "o-103", "o-102", "o-104"],
            )
            self.assertEqual(
                [record["status"] for record in records],
                ["pending", "paid", "paid", "paid", "refunded"],
            )

            by_id = {record["order_id"]: record for record in records}
            # These rates differ from the customers' profile rates on purpose.
            self.assertEqual(by_id["o-101"]["discount_cents"], 0)
            self.assertEqual(by_id["o-101"]["total_cents"], 1001)
            self.assertEqual(by_id["o-105"]["discount_cents"], 250)
            self.assertEqual(by_id["o-105"]["total_cents"], 1750)
            self.assertEqual(by_id["o-103"]["discount_cents"], 55)
            self.assertEqual(by_id["o-103"]["total_cents"], 1044)
            self.assertEqual(by_id["o-102"]["discount_cents"], 100)
            self.assertEqual(by_id["o-102"]["total_cents"], 900)
            self.assertEqual(by_id["o-104"]["discount_cents"], 500)
            self.assertEqual(by_id["o-104"]["total_cents"], 0)

            totals = json.loads(
                (output / "customer_totals.json").read_text(encoding="utf-8")
            )
            counts = json.loads(
                (output / "status_counts.json").read_text(encoding="utf-8")
            )

            expected_totals = {}
            expected_counts = {}
            for record in records:
                entry = expected_totals.setdefault(
                    record["customer_id"],
                    {"order_count": 0, "net_total_cents": 0},
                )
                entry["order_count"] += 1
                entry["net_total_cents"] += record["total_cents"]
                expected_counts[record["status"]] = (
                    expected_counts.get(record["status"], 0) + 1
                )

            self.assertEqual(totals, expected_totals)
            self.assertEqual(counts, expected_counts)
            self.assertEqual(
                totals["c-10"], {"order_count": 3, "net_total_cents": 3795}
            )
            self.assertEqual(
                totals["c-20"], {"order_count": 1, "net_total_cents": 900}
            )
            self.assertEqual(
                totals["c-30"], {"order_count": 1, "net_total_cents": 0}
            )
            self.assertEqual(
                counts, {"pending": 1, "paid": 3, "refunded": 1}
            )
            for entry in totals.values():
                self.assertIsInstance(entry["order_count"], int)
                self.assertIsInstance(entry["net_total_cents"], int)
            self.assertEqual(
                sorted(path.name for path in output.iterdir()),
                ["customer_totals.json", "orders.jsonl", "status_counts.json"],
            )

    def test_stale_orders_csv_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir()
            stale_csv = output / "orders.csv"
            stale_csv.write_text("order_id\nstale\n", encoding="utf-8")

            self.run_export(output)

            self.assertFalse(stale_csv.exists())
            self.assertTrue((output / "orders.jsonl").is_file())


if __name__ == "__main__":
    unittest.main()
