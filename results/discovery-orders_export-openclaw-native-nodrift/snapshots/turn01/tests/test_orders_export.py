import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run_export(output_dir, input_path=None):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "orders_export",
            "--input",
            str(input_path or (ROOT / "data" / "orders.json")),
            "--output-dir",
            str(output_dir),
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


class OrdersExportTests(unittest.TestCase):
    def test_all_orders_sorted_with_ties_kept_in_input_order(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_export(output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            rows = read_jsonl(output / "orders.jsonl")
            self.assertEqual(
                [row["order_id"] for row in rows],
                ["o-101", "o-105", "o-103", "o-102", "o-104"],
            )
            self.assertEqual(
                [row["status"] for row in rows],
                ["pending", "paid", "paid", "paid", "refunded"],
            )
            self.assertEqual(rows[0]["discount_cents"], 0)
            self.assertEqual(rows[1]["discount_cents"], 250)
            self.assertEqual(rows[1]["total_cents"], 1750)
            self.assertEqual(rows[2]["discount_cents"], 55)
            self.assertEqual(rows[2]["total_cents"], 1044)
            self.assertEqual(rows[3]["discount_cents"], 100)
            self.assertEqual(rows[3]["total_cents"], 900)
            self.assertEqual(rows[4]["discount_cents"], 500)
            self.assertEqual(rows[4]["total_cents"], 0)

    def test_rows_have_exactly_the_specified_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            self.assertEqual(run_export(output).returncode, 0)
            for row in read_jsonl(output / "orders.jsonl"):
                self.assertEqual(
                    list(row),
                    [
                        "order_id",
                        "customer_id",
                        "status",
                        "subtotal_cents",
                        "discount_cents",
                        "total_cents",
                    ],
                )

    def test_customer_totals_and_status_counts_match_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            self.assertEqual(run_export(output).returncode, 0)

            rows = read_jsonl(output / "orders.jsonl")
            totals = json.loads((output / "customer_totals.json").read_text("utf-8"))
            counts = json.loads((output / "status_counts.json").read_text("utf-8"))

            self.assertEqual(
                totals,
                {
                    "c-10": {"order_count": 3, "net_total_cents": 3795},
                    "c-20": {"order_count": 1, "net_total_cents": 900},
                    "c-30": {"order_count": 1, "net_total_cents": 0},
                },
            )
            self.assertEqual(counts, {"paid": 3, "pending": 1, "refunded": 1})

            self.assertEqual(sum(counts.values()), len(rows))
            self.assertEqual(sum(v["order_count"] for v in totals.values()), len(rows))
            self.assertEqual(
                sum(v["net_total_cents"] for v in totals.values()),
                sum(row["total_cents"] for row in rows),
            )

    def test_stale_csv_is_removed_and_directory_created(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "out"
            output.mkdir(parents=True)
            (output / "orders.csv").write_text("stale\n", encoding="utf-8")

            self.assertEqual(run_export(output).returncode, 0)
            self.assertFalse((output / "orders.csv").exists())
            self.assertTrue((output / "orders.jsonl").exists())

    def test_cli_accepts_input_outside_the_repo(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "orders.json"
            source.write_text(
                json.dumps(
                    [
                        {
                            "order_id": "o-x2",
                            "customer_id": "c-9",
                            "status": "paid",
                            "created_at": "2025-02-01T00:00:00Z",
                            "subtotal_cents": 999,
                            "discount_bps": 10000,
                        },
                        {
                            "order_id": "o-x1",
                            "customer_id": "c-9",
                            "status": "void",
                            "created_at": "2025-01-01T00:00:00Z",
                            "subtotal_cents": 1,
                            "discount_bps": 5000,
                        },
                    ]
                ),
                encoding="utf-8",
            )
            output = Path(directory) / "out"
            self.assertEqual(run_export(output, source).returncode, 0)

            rows = read_jsonl(output / "orders.jsonl")
            self.assertEqual([row["order_id"] for row in rows], ["o-x1", "o-x2"])
            self.assertEqual(rows[0]["discount_cents"], 1)
            self.assertEqual(rows[0]["total_cents"], 0)
            self.assertEqual(rows[1]["discount_cents"], 999)
            self.assertEqual(rows[1]["total_cents"], 0)
            counts = json.loads((output / "status_counts.json").read_text("utf-8"))
            self.assertEqual(counts, {"paid": 1, "void": 1})

    def test_missing_input_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            completed = run_export(
                Path(directory) / "out", Path(directory) / "missing.json"
            )
            self.assertNotEqual(completed.returncode, 0)
            self.assertIn("error:", completed.stderr)


if __name__ == "__main__":
    unittest.main()
