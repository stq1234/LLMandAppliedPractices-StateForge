import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ExportReportsTests(unittest.TestCase):
    def run_export(self, entry_args, orders_path, customers_path, output_dir):
        completed = subprocess.run(
            [
                *entry_args,
                "--input",
                str(orders_path),
                "--customers",
                str(customers_path),
                "--output-dir",
                str(output_dir),
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def read_outputs(self, output_dir):
        with (output_dir / "orders.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        customer_totals = json.loads(
            (output_dir / "customer_totals.json").read_text(encoding="utf-8")
        )
        status_counts = json.loads(
            (output_dir / "status_counts.json").read_text(encoding="utf-8")
        )
        return rows, customer_totals, status_counts

    def test_reports_match_csv_rows_and_rounding(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            orders_path = base / "orders.json"
            customers_path = base / "customers.json"
            output_dir = base / "nested" / "exports"

            orders_path.write_text(
                json.dumps(
                    [
                        {
                            "order_id": "first",
                            "customer_id": "c1",
                            "status": "paid",
                            "created_at": "2025-01-02T00:00:00Z",
                            "subtotal_cents": 1001,
                        },
                        {
                            "order_id": "second",
                            "customer_id": "c1",
                            "status": "paid",
                            "created_at": "2025-01-02T00:00:00Z",
                            "subtotal_cents": 1999,
                        },
                        {
                            "order_id": "newest",
                            "customer_id": "c2",
                            "status": "paid",
                            "created_at": "2025-01-03T00:00:00Z",
                            "subtotal_cents": 500,
                        },
                        {
                            "order_id": "skipped",
                            "customer_id": "c2",
                            "status": "refunded",
                            "created_at": "2025-01-04T00:00:00Z",
                            "subtotal_cents": 999,
                        },
                    ]
                ),
                encoding="utf-8",
            )
            customers_path.write_text(
                json.dumps(
                    {"c1": {"discount_bps": 1250}, "c2": {"discount_bps": 500}}
                ),
                encoding="utf-8",
            )

            self.run_export(
                [sys.executable, str(ROOT / "export_orders.py")],
                orders_path,
                customers_path,
                output_dir,
            )
            rows, customer_totals, status_counts = self.read_outputs(output_dir)

            self.assertEqual(
                [row["order_id"] for row in rows], ["newest", "first", "second"]
            )
            self.assertEqual(
                [row["discount_cents"] for row in rows], ["25", "125", "250"]
            )
            self.assertEqual(
                customer_totals,
                {
                    "c1": {"order_count": 2, "net_total_cents": 2625},
                    "c2": {"order_count": 1, "net_total_cents": 475},
                },
            )
            self.assertEqual(status_counts, {"paid": 3})
            self.assertEqual(
                sum(int(row["total_cents"]) for row in rows),
                sum(total["net_total_cents"] for total in customer_totals.values()),
            )

    def test_package_entry_point_writes_the_same_reports(self):
        expected = {
            "orders.csv",
            "customer_totals.json",
            "status_counts.json",
        }
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            standalone_dir = base / "standalone"
            package_dir = base / "package"
            orders_path = ROOT / "data" / "orders.json"
            customers_path = ROOT / "data" / "customers.json"

            self.run_export(
                [sys.executable, str(ROOT / "export_orders.py")],
                orders_path,
                customers_path,
                standalone_dir,
            )
            self.run_export(
                [sys.executable, "-m", "orders_export"],
                orders_path,
                customers_path,
                package_dir,
            )

            standalone = self.read_outputs(standalone_dir)
            package = self.read_outputs(package_dir)
            self.assertEqual(standalone, package)
            self.assertEqual(
                {path.name for path in standalone_dir.iterdir()}, expected
            )


if __name__ == "__main__":
    unittest.main()
