import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class OrdersExportSmokeTests(unittest.TestCase):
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
        with (output / "orders.csv").open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))

    def test_paid_csv_is_sorted_newest_first(self):
        rows = self._read_rows(self._run_export())
        self.assertEqual([row["order_id"] for row in rows], ["o-103", "o-102", "o-105"])
        self.assertEqual([row["status"] for row in rows], ["paid", "paid", "paid"])

    def test_discount_comes_from_customer_profile(self):
        rows = self._read_rows(self._run_export())
        by_id = {row["order_id"]: row for row in rows}
        # c-10 is 1000 bps: (1099 * 1000 + 5000) // 10000 == 110, not the
        # order's own decoy discount_bps of 500 (which would give 55).
        self.assertEqual(by_id["o-103"]["discount_cents"], "110")
        self.assertEqual(by_id["o-103"]["total_cents"], "989")
        for row in rows:
            self.assertEqual(
                int(row["subtotal_cents"]) - int(row["discount_cents"]),
                int(row["total_cents"]),
            )

    def test_reports_reconcile_with_csv(self):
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
            entry["net_total_cents"] += int(row["total_cents"])
        self.assertEqual(totals, expected_totals)

        expected_counts = {}
        for row in rows:
            expected_counts[row["status"]] = expected_counts.get(row["status"], 0) + 1
        self.assertEqual(counts, expected_counts)

        self.assertEqual(sum(counts.values()), len(rows))
        self.assertEqual(
            sum(entry["order_count"] for entry in totals.values()), len(rows)
        )


if __name__ == "__main__":
    unittest.main()
