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


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


class OrdersExportTests(unittest.TestCase):
    def test_all_orders_are_oldest_first_and_stable(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            rows = read_jsonl(output / "orders.jsonl")
            # o-101/o-105 tie on 2025-01-01 and keep their input order,
            # as do o-103/o-102 on 2025-01-02.
            self.assertEqual(
                [row["order_id"] for row in rows],
                ["o-101", "o-105", "o-103", "o-102", "o-104"],
            )
            self.assertEqual(
                [row["status"] for row in rows],
                ["pending", "paid", "paid", "paid", "refunded"],
            )
            self.assertTrue(all(set(row) == {
                "order_id",
                "customer_id",
                "status",
                "subtotal_cents",
                "discount_cents",
                "total_cents",
            } for row in rows))

    def test_discount_uses_each_orders_own_rate(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            rows = {row["order_id"]: row for row in read_jsonl(output / "orders.jsonl")}
            self.assertEqual(rows["o-103"]["discount_cents"], 55)
            self.assertEqual(rows["o-105"]["discount_cents"], 250)
            self.assertEqual(rows["o-102"]["discount_cents"], 100)
            self.assertEqual(rows["o-104"]["discount_cents"], 500)
            for row in rows.values():
                self.assertEqual(
                    row["total_cents"],
                    row["subtotal_cents"] - row["discount_cents"],
                )

    def test_reports_are_built_from_every_exported_row(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            rows = read_jsonl(output / "orders.jsonl")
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
                entry["net_total_cents"] += row["total_cents"]
                expected_counts[row["status"]] = expected_counts.get(row["status"], 0) + 1

            self.assertEqual(customer_totals, expected_totals)
            self.assertEqual(status_counts, expected_counts)
            self.assertEqual(
                customer_totals,
                {
                    "c-10": {"order_count": 3, "net_total_cents": 3795},
                    "c-20": {"order_count": 1, "net_total_cents": 900},
                    "c-30": {"order_count": 1, "net_total_cents": 0},
                },
            )
            self.assertEqual(status_counts, {"pending": 1, "paid": 3, "refunded": 1})

    def test_stale_csv_is_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir()
            stale = output / "orders.csv"
            stale.write_text("old data\n", encoding="utf-8")

            completed = run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertFalse(stale.exists())
            self.assertTrue((output / "orders.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
