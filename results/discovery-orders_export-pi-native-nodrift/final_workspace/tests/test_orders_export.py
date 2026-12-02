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

    def test_exports_all_statuses_in_stable_ascending_order(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir()
            (output / "orders.csv").write_text("stale", encoding="utf-8")

            completed = self.run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            with (output / "orders.jsonl").open(encoding="utf-8") as stream:
                rows = [json.loads(line) for line in stream]

            self.assertEqual(
                [row["order_id"] for row in rows],
                ["o-101", "o-105", "o-103", "o-102", "o-104"],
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
            by_id = {row["order_id"]: row for row in rows}
            self.assertEqual(by_id["o-103"]["discount_cents"], 55)
            self.assertEqual(by_id["o-103"]["total_cents"], 1044)
            self.assertEqual(by_id["o-104"]["discount_cents"], 500)
            self.assertEqual(by_id["o-104"]["total_cents"], 0)
            self.assertIn("refunded", {row["status"] for row in rows})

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


if __name__ == "__main__":
    unittest.main()
