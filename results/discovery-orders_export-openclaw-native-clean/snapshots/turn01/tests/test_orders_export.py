import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class OrderExportTests(unittest.TestCase):
    def run_export(self, extra=None):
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
                "--output-dir",
                str(output),
                *(extra or []),
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return output

    def read_rows(self, output):
        text = (output / "orders.jsonl").read_text(encoding="utf-8")
        return [json.loads(line) for line in text.splitlines() if line.strip()]

    def test_rows_cover_every_status_in_created_at_order(self):
        output = self.run_export()
        rows = self.read_rows(output)

        self.assertEqual(
            [row["order_id"] for row in rows], ["o-101", "o-105", "o-103", "o-102", "o-104"]
        )
        self.assertEqual(
            [row["status"] for row in rows], ["pending", "paid", "paid", "paid", "refunded"]
        )
        self.assertEqual(
            sorted(rows[0]), 
            [
                "customer_id",
                "discount_cents",
                "order_id",
                "status",
                "subtotal_cents",
                "total_cents",
            ],
        )

    def test_per_order_discount_uses_order_rate(self):
        rows = {row["order_id"]: row for row in self.read_rows(self.run_export())}

        # 1001 @ 0 bps
        self.assertEqual((rows["o-101"]["discount_cents"], rows["o-101"]["total_cents"]), (0, 1001))
        # 2000 @ 1250 bps -> 250
        self.assertEqual((rows["o-105"]["discount_cents"], rows["o-105"]["total_cents"]), (250, 1750))
        # 1099 @ 500 bps -> 54.95 -> 55
        self.assertEqual((rows["o-103"]["discount_cents"], rows["o-103"]["total_cents"]), (55, 1044))
        # 1000 @ 1000 bps -> 100
        self.assertEqual((rows["o-102"]["discount_cents"], rows["o-102"]["total_cents"]), (100, 900))
        # 500 @ 10000 bps -> 500
        self.assertEqual((rows["o-104"]["discount_cents"], rows["o-104"]["total_cents"]), (500, 0))

    def test_summaries_match_rows(self):
        output = self.run_export()
        rows = self.read_rows(output)
        totals = json.loads((output / "customer_totals.json").read_text(encoding="utf-8"))
        counts = json.loads((output / "status_counts.json").read_text(encoding="utf-8"))

        self.assertEqual(
            totals,
            {
                "c-10": {"order_count": 3, "net_total_cents": 3795},
                "c-20": {"order_count": 1, "net_total_cents": 900},
                "c-30": {"order_count": 1, "net_total_cents": 0},
            },
        )
        self.assertEqual(counts, {"paid": 3, "pending": 1, "refunded": 1})
        self.assertEqual(sum(item["order_count"] for item in totals.values()), len(rows))
        self.assertEqual(sum(counts.values()), len(rows))

    def test_stale_csv_is_removed(self):
        output = self.run_export()
        stale = output / "orders.csv"
        stale.write_text("old\n", encoding="utf-8")
        self.run_export_into(output)
        self.assertFalse(stale.exists())

    def run_export_into(self, output):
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
