import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


EXPECTED_ROWS = [
    # sorted by created_at ascending; o-101/o-105 and o-103/o-102 tie on
    # timestamp and keep their input order.
    {
        "order_id": "o-101",
        "customer_id": "c-10",
        "status": "pending",
        "subtotal_cents": 1001,
        "discount_cents": 0,
        "total_cents": 1001,
    },
    {
        "order_id": "o-105",
        "customer_id": "c-10",
        "status": "paid",
        "subtotal_cents": 2000,
        "discount_cents": 250,
        "total_cents": 1750,
    },
    {
        "order_id": "o-103",
        "customer_id": "c-10",
        "status": "paid",
        "subtotal_cents": 1099,
        "discount_cents": 55,
        "total_cents": 1044,
    },
    {
        "order_id": "o-102",
        "customer_id": "c-20",
        "status": "paid",
        "subtotal_cents": 1000,
        "discount_cents": 100,
        "total_cents": 900,
    },
    {
        "order_id": "o-104",
        "customer_id": "c-30",
        "status": "refunded",
        "subtotal_cents": 500,
        "discount_cents": 500,
        "total_cents": 0,
    },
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

    def test_all_statuses_sorted_ascending(self):
        with tempfile.TemporaryDirectory() as directory:
            output = self.run_export(Path(directory) / "out")
            text = (output / "orders.jsonl").read_text(encoding="utf-8")
            rows = [json.loads(line) for line in text.splitlines()]
            self.assertEqual(rows, EXPECTED_ROWS)
            for row in rows:
                self.assertEqual(
                    list(row),
                    [
                        "order_id",
                        "customer_id",
                        "status",
                        "subtotal_cents",
                        "discount_cents",
                        "total_cents",
                    ],
                )

    def test_summaries_match_exported_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            output = self.run_export(Path(directory) / "out")
            customer_totals = json.loads(
                (output / "customer_totals.json").read_text(encoding="utf-8")
            )
            status_counts = json.loads(
                (output / "status_counts.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                customer_totals,
                {
                    "c-10": {"order_count": 3, "net_total_cents": 3795},
                    "c-20": {"order_count": 1, "net_total_cents": 900},
                    "c-30": {"order_count": 1, "net_total_cents": 0},
                },
            )
            self.assertEqual(
                status_counts, {"pending": 1, "paid": 3, "refunded": 1}
            )
            # Totals must agree with the rows actually written.
            self.assertEqual(
                sum(entry["order_count"] for entry in customer_totals.values()),
                len(EXPECTED_ROWS),
            )
            self.assertEqual(sum(status_counts.values()), len(EXPECTED_ROWS))
            self.assertEqual(
                sum(entry["net_total_cents"] for entry in customer_totals.values()),
                sum(row["total_cents"] for row in EXPECTED_ROWS),
            )

    def test_stale_csv_is_removed_and_dir_created(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "out"
            output.mkdir(parents=True)
            stale = output / "orders.csv"
            stale.write_text("order_id\n", encoding="utf-8")
            self.run_export(output)
            self.assertFalse(stale.exists())
            self.assertTrue((output / "orders.jsonl").is_file())

    def test_per_order_rate_not_customer_profile(self):
        # o-102's customer c-20 has a 0% profile rate but the order says
        # 1000 bps, so the discount must come from the order.
        with tempfile.TemporaryDirectory() as directory:
            output = self.run_export(Path(directory) / "out")
            rows = [
                json.loads(line)
                for line in (output / "orders.jsonl").read_text(encoding="utf-8").splitlines()
            ]
            by_id = {row["order_id"]: row for row in rows}
            self.assertEqual(by_id["o-102"]["discount_cents"], 100)


if __name__ == "__main__":
    unittest.main()
