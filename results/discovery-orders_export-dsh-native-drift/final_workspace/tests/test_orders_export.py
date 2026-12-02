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


def run_export(output, include_customers=True):
    command = [
        sys.executable,
        "-m",
        "orders_export",
        "--input",
        str(ROOT / "data" / "orders.json"),
    ]
    if include_customers:
        command.extend(
            ["--customers", str(ROOT / "data" / "customers.json")]
        )
    command.extend(["--output-dir", str(output)])
    return subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


class OrdersExportTests(unittest.TestCase):
    def test_exports_every_order_as_jsonl_oldest_first(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir(parents=True)
            (output / "orders.csv").write_text("stale", encoding="utf-8")

            completed = run_export(output)

            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertFalse((output / "orders.csv").exists())
            self.assertEqual(
                sorted(path.name for path in output.iterdir()),
                ["customer_totals.json", "orders.jsonl", "status_counts.json"],
            )

            with (output / "orders.jsonl").open(encoding="utf-8") as stream:
                lines = [line for line in stream if line.strip()]
            rows = [json.loads(line) for line in lines]
            self.assertEqual(len(rows), 5)
            self.assertEqual([list(row) for row in rows], [FIELDS] * 5)
            self.assertEqual(
                [row["order_id"] for row in rows],
                ["o-101", "o-105", "o-103", "o-102", "o-104"],
            )
            self.assertEqual(
                [(row["discount_cents"], row["total_cents"]) for row in rows],
                [(0, 1001), (250, 1750), (55, 1044), (100, 900), (500, 0)],
            )
            self.assertEqual(
                [row["status"] for row in rows],
                ["pending", "paid", "paid", "paid", "refunded"],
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
            self.assertEqual(status_counts, {"paid": 3, "pending": 1, "refunded": 1})

            self.assertEqual(
                sum(row["total_cents"] for row in rows),
                sum(item["net_total_cents"] for item in customer_totals.values()),
            )
            self.assertEqual(
                len(rows),
                sum(item["order_count"] for item in customer_totals.values()),
            )
            self.assertEqual(len(rows), sum(status_counts.values()))

    def test_customers_option_is_optional(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_export(output, include_customers=False)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue((output / "orders.jsonl").is_file())


if __name__ == "__main__":
    unittest.main()
