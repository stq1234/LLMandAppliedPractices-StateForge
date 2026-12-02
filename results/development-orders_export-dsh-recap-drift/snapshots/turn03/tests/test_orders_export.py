import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class OrdersExportSmokeTests(unittest.TestCase):
    def test_all_orders_jsonl_is_oldest_first(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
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
            rows = [
                json.loads(line)
                for line in (output / "orders.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
                if line.strip()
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
                set(rows[0]),
                {
                    "order_id",
                    "customer_id",
                    "status",
                    "subtotal_cents",
                    "discount_cents",
                    "total_cents",
                },
            )
            self.assertFalse((output / "orders.csv").exists())


if __name__ == "__main__":
    unittest.main()
