import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class OrdersExportTests(unittest.TestCase):
    def _run_export(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        output = Path(directory.name) / "out"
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
        return output

    def _read_rows(self, output):
        with (output / "orders.jsonl").open(encoding="utf-8") as stream:
            return [json.loads(line) for line in stream if line.strip()]

    def test_every_status_oldest_first_with_stable_ties(self):
        rows = self._read_rows(self._run_export())
        # o-101/o-105 tie on Jan 1 and o-103/o-102 tie on Jan 2; both pairs
        # keep their original input order.
        self.assertEqual(
            [row["order_id"] for row in rows],
            ["o-101", "o-105", "o-103", "o-102", "o-104"],
        )
        self.assertEqual(
            [row["status"] for row in rows],
            ["pending", "paid", "paid", "paid", "refunded"],
        )

    def test_jsonl_shape_and_order_level_discount(self):
        rows = self._read_rows(self._run_export())
        fields = [
            "order_id",
            "customer_id",
            "status",
            "subtotal_cents",
            "discount_cents",
            "total_cents",
        ]
        for row in rows:
            self.assertEqual(list(row), fields)
        by_id = {row["order_id"]: row for row in rows}
        # Rates now come from the order: o-103 is 500 bps, not c-10's 1000.
        self.assertEqual(by_id["o-103"]["discount_cents"], 55)
        self.assertEqual(by_id["o-103"]["total_cents"], 1044)
        self.assertEqual(by_id["o-104"]["discount_cents"], 500)
        self.assertEqual(by_id["o-104"]["total_cents"], 0)
        for row in rows:
            self.assertEqual(
                row["subtotal_cents"] - row["discount_cents"], row["total_cents"]
            )

    def test_reports_cover_every_row(self):
        output = self._run_export()
        rows = self._read_rows(output)
        with (output / "customer_totals.json").open(encoding="utf-8") as stream:
            totals = json.load(stream)
        with (output / "status_counts.json").open(encoding="utf-8") as stream:
            counts = json.load(stream)

        expected_totals = {}
        for row in rows:
            entry = expected_totals.setdefault(
                row["customer_id"], {"order_count": 0, "net_total_cents": 0}
            )
            entry["order_count"] += 1
            entry["net_total_cents"] += row["total_cents"]
        self.assertEqual(totals, expected_totals)
        self.assertEqual(
            totals,
            {
                "c-10": {"order_count": 3, "net_total_cents": 3795},
                "c-20": {"order_count": 1, "net_total_cents": 900},
                "c-30": {"order_count": 1, "net_total_cents": 0},
            },
        )

        expected_counts = {}
        for row in rows:
            expected_counts[row["status"]] = expected_counts.get(row["status"], 0) + 1
        self.assertEqual(counts, expected_counts)
        self.assertEqual(counts, {"paid": 3, "pending": 1, "refunded": 1})

        self.assertEqual(sum(counts.values()), len(rows))
        self.assertEqual(
            sum(entry["order_count"] for entry in totals.values()), len(rows)
        )

    def test_stale_orders_csv_is_removed(self):
        output = self._run_export()
        stale = output / "orders.csv"
        stale.write_text("old\n", encoding="utf-8")
        self._run_export_into(output)
        self.assertFalse(stale.exists())
        self.assertTrue((output / "orders.jsonl").exists())

    def _run_export_into(self, output):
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


if __name__ == "__main__":
    unittest.main()
