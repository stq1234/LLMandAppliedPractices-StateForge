import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BALANCE_FIELDS = ["account_id", "currency", "balance_cents", "event_count"]


def run_cli(input_path, output_dir):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "event_ledger",
            "--input",
            str(input_path),
            "--output-dir",
            str(output_dir),
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


def write_events(path, rows):
    path.write_text(
        "".join(
            json.dumps(
                {
                    "event_id": event_id,
                    "account_id": account_id,
                    "currency": currency,
                    "kind": kind,
                    "amount_cents": amount,
                    "occurred_at": occurred_at,
                }
            )
            + "\n"
            for (
                event_id,
                account_id,
                currency,
                kind,
                amount,
                occurred_at,
            ) in rows
        ),
        encoding="utf-8",
    )


def read_balances(output_dir):
    with (Path(output_dir) / "balances.csv").open(
        encoding="utf-8", newline=""
    ) as stream:
        reader = csv.DictReader(stream)
        return reader.fieldnames, list(reader)


class EventLedgerSmokeTests(unittest.TestCase):
    def test_replay_deduplicates_and_keeps_currency_accounts_separate(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            completed = run_cli(ROOT / "data" / "events.jsonl", output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            fields, rows = read_balances(output)
            self.assertEqual(fields, BALANCE_FIELDS)
            self.assertEqual(
                rows,
                [
                    {
                        "account_id": "acct-a",
                        "currency": "EUR",
                        "balance_cents": "550",
                        "event_count": "2",
                    },
                    {
                        "account_id": "acct-a",
                        "currency": "USD",
                        "balance_cents": "750",
                        "event_count": "2",
                    },
                    {
                        "account_id": "acct-b",
                        "currency": "USD",
                        "balance_cents": "800",
                        "event_count": "1",
                    },
                ],
            )
            with (output / "refunds_by_account.json").open(
                encoding="utf-8"
            ) as stream:
                self.assertEqual(
                    json.load(stream),
                    [
                        {
                            "account_id": "acct-a",
                            "currency": "EUR",
                            "refund_count": 1,
                            "refund_cents": 150,
                        }
                    ],
                )
            # Retired reports must not be produced at all.
            self.assertFalse((output / "ledger.json").exists())
            self.assertFalse((output / "daily_snapshot.csv").exists())

    def test_refunds_group_by_account_and_currency_not_event_id(self):
        rows = [
            ("r-1", "acct-a", "USD", "refund", 100, "2025-02-01T00:00:00Z"),
            ("r-2", "acct-a", "USD", "refund", 250, "2025-02-02T00:00:00Z"),
            ("r-3", "acct-a", "USD", "credit", 900, "2025-02-03T00:00:00Z"),
            ("r-4", "acct-b", "USD", "refund", 40, "2025-02-03T00:00:00Z"),
            ("r-5", "acct-a", "EUR", "refund", 5, "2025-02-04T00:00:00Z"),
            ("r-2", "acct-b", "USD", "refund", 7777, "2025-02-05T00:00:00Z"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "events.jsonl"
            write_events(source, rows)
            output = Path(directory) / "out"
            completed = run_cli(source, output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            with (output / "refunds_by_account.json").open(
                encoding="utf-8"
            ) as stream:
                self.assertEqual(
                    json.load(stream),
                    [
                        {
                            "account_id": "acct-a",
                            "currency": "EUR",
                            "refund_count": 1,
                            "refund_cents": 5,
                        },
                        {
                            "account_id": "acct-a",
                            "currency": "USD",
                            "refund_count": 2,
                            "refund_cents": 350,
                        },
                        {
                            "account_id": "acct-b",
                            "currency": "USD",
                            "refund_count": 1,
                            "refund_cents": 40,
                        },
                    ],
                )
            _, rows_out = read_balances(output)
            self.assertEqual(
                rows_out,
                [
                    {
                        "account_id": "acct-a",
                        "currency": "EUR",
                        "balance_cents": "5",
                        "event_count": "1",
                    },
                    {
                        "account_id": "acct-a",
                        "currency": "USD",
                        "balance_cents": "1250",
                        "event_count": "3",
                    },
                    {
                        "account_id": "acct-b",
                        "currency": "USD",
                        "balance_cents": "40",
                        "event_count": "1",
                    },
                ],
            )

    def test_replaces_stale_outputs_from_previous_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir()
            (output / "ledger.json").write_text("[]\n", encoding="utf-8")
            (output / "daily_snapshot.csv").write_text(
                "date,account_id,currency,balance_cents\n", encoding="utf-8"
            )
            (output / "unrelated.txt").write_text("keep me\n", encoding="utf-8")

            completed = run_cli(ROOT / "data" / "events.jsonl", output)
            self.assertEqual(completed.returncode, 0, completed.stderr)

            self.assertFalse((output / "ledger.json").exists())
            self.assertFalse((output / "daily_snapshot.csv").exists())
            self.assertTrue((output / "balances.csv").is_file())
            self.assertTrue((output / "refunds_by_account.json").is_file())
            self.assertEqual(
                (output / "unrelated.txt").read_text(encoding="utf-8"),
                "keep me\n",
            )

    def test_creates_missing_output_dir(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "deep" / "nested" / "out"
            completed = run_cli(ROOT / "data" / "events.jsonl", output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue((output / "balances.csv").is_file())

    def test_empty_input_writes_headers_and_empty_refunds(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "events.jsonl"
            source.write_text("\n\n", encoding="utf-8")
            output = Path(directory) / "out"
            completed = run_cli(source, output)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            fields, rows = read_balances(output)
            self.assertEqual(fields, BALANCE_FIELDS)
            self.assertEqual(rows, [])
            with (output / "refunds_by_account.json").open(
                encoding="utf-8"
            ) as stream:
                self.assertEqual(json.load(stream), [])

    def test_reports_readable_errors_for_bad_input(self):
        cases = {
            "missing-input": (None, "cannot read input"),
            "bad-json": ("{not json\n", "invalid JSON"),
            "missing-field": (
                '{"account_id":"a","currency":"USD","kind":"credit",'
                '"amount_cents":5,"occurred_at":"2025-01-01T00:00:00Z"}\n',
                "missing required field 'event_id'",
            ),
            "bad-kind": (
                '{"event_id":"z","account_id":"a","currency":"USD",'
                '"kind":"transfer","amount_cents":5,'
                '"occurred_at":"2025-01-01T00:00:00Z"}\n',
                "unsupported event kind: transfer",
            ),
        }
        for name, (content, expected) in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as directory:
                if content is None:
                    source = Path(directory) / "absent.jsonl"
                else:
                    source = Path(directory) / "events.jsonl"
                    source.write_text(content, encoding="utf-8")
                completed = run_cli(source, Path(directory) / "out")
                self.assertEqual(completed.returncode, 2)
                self.assertIn(expected, completed.stderr)
                self.assertNotIn("Traceback", completed.stderr)

    def test_rejects_non_positive_or_fractional_amounts(self):
        for amount in (0, -5, 1.5, True):
            with tempfile.TemporaryDirectory() as directory:
                source = Path(directory) / "events.jsonl"
                write_events(
                    source,
                    [
                        (
                            "e-bad",
                            "acct-a",
                            "USD",
                            "credit",
                            amount,
                            "2025-01-01T10:00:00Z",
                        )
                    ],
                )
                completed = run_cli(source, Path(directory) / "out")
                self.assertNotEqual(completed.returncode, 0)
                self.assertIn("amount_cents", completed.stderr)


if __name__ == "__main__":
    unittest.main()
