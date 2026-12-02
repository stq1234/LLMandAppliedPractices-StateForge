import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HEADER = [
    "order_id",
    "customer_id",
    "status",
    "subtotal_cents",
    "discount_cents",
    "total_cents",
]


class OrdersExportSmokeTests(unittest.TestCase):
    def run_export(self, orders, customers, output, workdir):
        orders_path = workdir / "orders.json"
        customers_path = workdir / "customers.json"
        orders_path.write_text(json.dumps(orders), encoding="utf-8")
        customers_path.write_text(json.dumps(customers), encoding="utf-8")
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "orders_export",
                "--input",
                str(orders_path),
                "--customers",
                str(customers_path),
                "--output-dir",
                str(output),
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        with (output / "orders.csv").open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            rows = list(reader)
            self.assertEqual(reader.fieldnames, HEADER)
        return rows

    def test_paid_csv_is_sorted_newest_first(self):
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
            with (output / "orders.csv").open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([row["order_id"] for row in rows], ["o-103", "o-102", "o-105"])
            self.assertEqual([row["status"] for row in rows], ["paid", "paid", "paid"])
            self.assertEqual(
                [row["discount_cents"] for row in rows], ["110", "0", "200"]
            )
            self.assertEqual(
                [row["total_cents"] for row in rows], ["989", "1000", "1800"]
            )

    def test_equal_timestamps_keep_input_order_and_timezones_are_respected(self):
        orders = [
            {"order_id": "a", "customer_id": "c1", "status": "paid",
             "created_at": "2025-01-02T12:00:00Z", "subtotal_cents": 1000},
            {"order_id": "b", "customer_id": "c1", "status": "paid",
             "created_at": "2025-01-02T12:00:00+00:00", "subtotal_cents": 2000},
            {"order_id": "c", "customer_id": "c1", "status": "paid",
             "created_at": "2025-01-02T13:00:00+01:00", "subtotal_cents": 3000},
            {"order_id": "d", "customer_id": "c1", "status": "paid",
             "created_at": "2025-01-02T12:30:00Z", "subtotal_cents": 4000},
        ]
        customers = {"c1": {"discount_bps": 333}}
        with tempfile.TemporaryDirectory() as directory:
            rows = self.run_export(
                orders, customers, Path(directory) / "nested" / "out", Path(directory)
            )
        self.assertEqual([row["order_id"] for row in rows], ["d", "a", "b", "c"])

    def test_discount_uses_customer_profile_rate_and_rounds_to_nearest_cent(self):
        orders = [
            {"order_id": "o1", "customer_id": "c1", "status": "paid",
             "created_at": "2025-01-01T00:00:00Z", "subtotal_cents": 1099,
             "discount_bps": 5000},
            {"order_id": "o2", "customer_id": "c2", "status": "paid",
             "created_at": "2025-01-01T00:00:00Z", "subtotal_cents": 1001},
            {"order_id": "o3", "customer_id": "c3", "status": "paid",
             "created_at": "2025-01-01T00:00:00Z", "subtotal_cents": 5},
        ]
        customers = {
            "c1": {"discount_bps": 1250},
            "c2": {"discount_bps": 500},
            "c3": {"discount_bps": 10000},
        }
        with tempfile.TemporaryDirectory() as directory:
            rows = self.run_export(
                orders, customers, Path(directory) / "out", Path(directory)
            )
        by_id = {row["order_id"]: row for row in rows}
        # 1099 * 1250 = 1,373,750 -> +5000 //10000 = 137 cents
        self.assertEqual(by_id["o1"]["discount_cents"], "137")
        self.assertEqual(by_id["o1"]["total_cents"], "962")
        # 1001 * 500 = 500,500 -> 50500 //10000 = 50 cents (5.005 rounds to 5.01 half-up-ish)
        self.assertEqual(by_id["o2"]["discount_cents"], "50")
        self.assertEqual(by_id["o3"]["discount_cents"], "5")

    def test_reports_match_exported_rows(self):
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

            with (output / "orders.csv").open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            customer_totals = json.loads(
                (output / "customer_totals.json").read_text(encoding="utf-8")
            )
            status_counts = json.loads(
                (output / "status_counts.json").read_text(encoding="utf-8")
            )

            expected_totals = {}
            expected_status = {}
            for row in rows:
                entry = expected_totals.setdefault(
                    row["customer_id"], {"order_count": 0, "net_total_cents": 0}
                )
                entry["order_count"] += 1
                entry["net_total_cents"] += int(row["total_cents"])
                expected_status[row["status"]] = (
                    expected_status.get(row["status"], 0) + 1
                )

            self.assertEqual(customer_totals, expected_totals)
            self.assertEqual(status_counts, expected_status)
            self.assertEqual(
                customer_totals,
                {
                    "c-10": {"order_count": 2, "net_total_cents": 2789},
                    "c-20": {"order_count": 1, "net_total_cents": 1000},
                },
            )
            self.assertEqual(status_counts, {"paid": 3})
            self.assertEqual(
                sum(entry["net_total_cents"] for entry in customer_totals.values()),
                sum(int(row["total_cents"]) for row in rows),
            )

    def test_empty_result_writes_empty_reports_and_creates_directory(self):
        orders = [
            {"order_id": "x", "customer_id": "c1", "status": "pending",
             "created_at": "2025-01-01T00:00:00Z", "subtotal_cents": 500},
        ]
        customers = {"c1": {"discount_bps": 250}}
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "deep" / "nested" / "out"
            rows = self.run_export(orders, customers, output, Path(directory))
            self.assertEqual(rows, [])
            self.assertEqual(
                json.loads((output / "customer_totals.json").read_text("utf-8")), {}
            )
            self.assertEqual(
                json.loads((output / "status_counts.json").read_text("utf-8")), {}
            )


if __name__ == "__main__":
    unittest.main()
