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


def run_cli(args, cwd=ROOT):
    return subprocess.run(
        [sys.executable, "-m", "orders_export", *args],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )


class OrdersExportTests(unittest.TestCase):
    def export(self, orders, output, workdir=None, extra_args=()):
        workdir = Path(workdir or output.parent)
        workdir.mkdir(parents=True, exist_ok=True)
        orders_path = workdir / "orders.json"
        orders_path.write_text(json.dumps(orders), encoding="utf-8")
        completed = run_cli(
            ["--input", str(orders_path), "--output-dir", str(output), *extra_args]
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        with (output / "orders.jsonl").open(encoding="utf-8") as stream:
            rows = [json.loads(line) for line in stream if line.strip()]
        for row in rows:
            self.assertEqual(list(row), FIELDS)
        return rows

    def read_json(self, path):
        return json.loads(Path(path).read_text(encoding="utf-8"))

    def test_jsonl_covers_all_statuses_oldest_first_with_input_order_ties(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_cli(
                [
                    "--input", str(ROOT / "data" / "orders.json"),
                    "--customers", str(ROOT / "data" / "customers.json"),
                    "--output-dir", str(output),
                ]
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            lines = (output / "orders.jsonl").read_text(encoding="utf-8").splitlines()
        rows = [json.loads(line) for line in lines]
        # Oldest first; o-101/o-105 and o-103/o-102 share timestamps so they
        # keep the order they appear in data/orders.json.
        self.assertEqual(
            [row["order_id"] for row in rows],
            ["o-101", "o-105", "o-103", "o-102", "o-104"],
        )
        self.assertEqual(
            [row["status"] for row in rows],
            ["pending", "paid", "paid", "paid", "refunded"],
        )
        self.assertFalse((output / "orders.csv").exists())

    def test_discount_comes_from_order_not_customer_profile(self):
        orders = [
            {"order_id": "o1", "customer_id": "c1", "status": "paid",
             "created_at": "2025-01-01T00:00:00Z", "subtotal_cents": 1099,
             "discount_bps": 1250},
        ]
        # A customer file that would give a different answer must not matter.
        customers = {"c1": {"discount_bps": 9999}}
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)
            (workdir / "customers.json").write_text(
                json.dumps(customers), encoding="utf-8"
            )
            rows = self.export(
                orders,
                workdir / "out",
                workdir,
                extra_args=["--customers", str(workdir / "customers.json")],
            )
        # 1099 * 1250 = 1,373,750 -> (1373750 + 5000) // 10000 = 137
        self.assertEqual(rows[0]["discount_cents"], 137)
        self.assertEqual(rows[0]["total_cents"], 962)

    def test_rounding_is_nearest_cent(self):
        orders = [
            {"order_id": "up", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-01T00:00:00Z", "subtotal_cents": 1001,
             "discount_bps": 500},
            {"order_id": "down", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-01T00:00:00Z", "subtotal_cents": 1009,
             "discount_bps": 500},
            {"order_id": "full", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-01T00:00:00Z", "subtotal_cents": 5,
             "discount_bps": 10000},
            {"order_id": "zero", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-01T00:00:00Z", "subtotal_cents": 7,
             "discount_bps": 0},
        ]
        with tempfile.TemporaryDirectory() as directory:
            rows = self.export(orders, Path(directory) / "out")
        by_id = {row["order_id"]: row for row in rows}
        # 1001 * 500 = 500,500 -> 505000 // 10000 = 50
        self.assertEqual(by_id["up"]["discount_cents"], 50)
        # 1009 * 500 = 504,500 -> 509500 // 10000 = 50
        self.assertEqual(by_id["down"]["discount_cents"], 50)
        self.assertEqual(by_id["full"]["discount_cents"], 5)
        self.assertEqual(by_id["full"]["total_cents"], 0)
        self.assertEqual(by_id["zero"]["discount_cents"], 0)

    def test_sort_uses_real_timestamps_not_strings(self):
        orders = [
            # 06:00Z, but sorts before "midnight" if compared as text.
            {"order_id": "offset", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-02T07:00:00+01:00", "subtotal_cents": 1,
             "discount_bps": 0},
            {"order_id": "first", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-02T01:00:00Z", "subtotal_cents": 1,
             "discount_bps": 0},
            {"order_id": "last", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-02T09:00:00Z", "subtotal_cents": 1,
             "discount_bps": 0},
        ]
        with tempfile.TemporaryDirectory() as directory:
            rows = self.export(orders, Path(directory) / "out")
        self.assertEqual(
            [row["order_id"] for row in rows], ["first", "offset", "last"]
        )

    def test_reports_cover_every_exported_row_and_match_jsonl(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_cli(
                [
                    "--input", str(ROOT / "data" / "orders.json"),
                    "--output-dir", str(output),
                ]
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            rows = [
                json.loads(line)
                for line in (output / "orders.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
            ]
            totals = self.read_json(output / "customer_totals.json")
            statuses = self.read_json(output / "status_counts.json")

        expected_totals = {}
        expected_statuses = {}
        for row in rows:
            entry = expected_totals.setdefault(
                row["customer_id"], {"order_count": 0, "net_total_cents": 0}
            )
            entry["order_count"] += 1
            entry["net_total_cents"] += row["total_cents"]
            expected_statuses[row["status"]] = (
                expected_statuses.get(row["status"], 0) + 1
            )

        self.assertEqual(totals, expected_totals)
        self.assertEqual(statuses, expected_statuses)
        self.assertEqual(
            totals,
            {
                "c-10": {"order_count": 3, "net_total_cents": 3795},
                "c-20": {"order_count": 1, "net_total_cents": 900},
                "c-30": {"order_count": 1, "net_total_cents": 0},
            },
        )
        self.assertEqual(statuses, {"paid": 3, "pending": 1, "refunded": 1})
        self.assertEqual(
            sum(entry["net_total_cents"] for entry in totals.values()),
            sum(row["total_cents"] for row in rows),
        )
        self.assertEqual(
            sum(statuses.values()), len(rows)
        )

    def test_stale_orders_csv_is_removed_but_other_files_survive(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir()
            stale = output / "orders.csv"
            stale.write_text("order_id\nold\n", encoding="utf-8")
            keep = output / "notes.txt"
            keep.write_text("keep me", encoding="utf-8")
            self.export(
                [
                    {"order_id": "a", "customer_id": "c", "status": "paid",
                     "created_at": "2025-01-01T00:00:00Z", "subtotal_cents": 1,
                     "discount_bps": 0},
                ],
                output,
            )
            self.assertFalse(stale.exists())
            self.assertTrue((output / "orders.jsonl").is_file())
            self.assertEqual(keep.read_text(encoding="utf-8"), "keep me")

    def test_output_dir_is_created_and_empty_input_writes_empty_reports(self):
        orders = [
            {"order_id": "a", "customer_id": "c", "status": "paid",
             "created_at": "2025-01-01T00:00:00Z", "subtotal_cents": 1,
             "discount_bps": 0},
        ]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "deep" / "nested" / "out"
            rows = self.export(orders, output)
            self.assertEqual([row["order_id"] for row in rows], ["a"])

            empty_output = Path(directory) / "empty" / "out"
            self.assertEqual(self.export([], empty_output, Path(directory) / "e"),
                             [])
            self.assertEqual(
                (empty_output / "orders.jsonl").read_text(encoding="utf-8"), ""
            )
            self.assertEqual(
                self.read_json(empty_output / "customer_totals.json"), {}
            )
            self.assertEqual(self.read_json(empty_output / "status_counts.json"), {})


if __name__ == "__main__":
    unittest.main()
