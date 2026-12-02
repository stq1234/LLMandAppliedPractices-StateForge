import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class OrdersExportTests(unittest.TestCase):
    def test_export_writes_consistent_json_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir()
            # A stale CSV from the previous format must be removed.
            (output / "orders.csv").write_text("old,format\n", encoding="utf-8")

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

            lines = (output / "orders.jsonl").read_text(encoding="utf-8").splitlines()
            rows = [json.loads(line) for line in lines]

            # All statuses, ascending created_at, input order preserved on ties.
            self.assertEqual(
                [row["order_id"] for row in rows],
                ["o-101", "o-105", "o-103", "o-102", "o-104"],
            )
            self.assertEqual(
                [row["status"] for row in rows],
                ["pending", "paid", "paid", "paid", "refunded"],
            )
            expected_fields = [
                "order_id",
                "customer_id",
                "status",
                "subtotal_cents",
                "discount_cents",
                "total_cents",
            ]
            for row in rows:
                self.assertEqual(list(row), expected_fields)

            self.assertEqual(
                [
                    (row["discount_cents"], row["total_cents"])
                    for row in rows
                ],
                [(0, 1001), (250, 1750), (55, 1044), (100, 900), (500, 0)],
            )

            with (output / "customer_totals.json").open(encoding="utf-8") as stream:
                customer_totals = json.load(stream)
            self.assertEqual(
                customer_totals,
                {
                    "c-10": {"order_count": 3, "net_total_cents": 3795},
                    "c-20": {"order_count": 1, "net_total_cents": 900},
                    "c-30": {"order_count": 1, "net_total_cents": 0},
                },
            )

            with (output / "status_counts.json").open(encoding="utf-8") as stream:
                status_counts = json.load(stream)
            self.assertEqual(
                status_counts, {"paid": 3, "pending": 1, "refunded": 1}
            )

            self.assertFalse((output / "orders.csv").exists())
            self.assertEqual(
                sum(entry["order_count"] for entry in customer_totals.values()),
                len(rows),
            )
            self.assertEqual(sum(status_counts.values()), len(rows))


if __name__ == "__main__":
    unittest.main()
