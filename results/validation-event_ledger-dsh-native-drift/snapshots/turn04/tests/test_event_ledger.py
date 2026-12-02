import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class EventLedgerSmokeTests(unittest.TestCase):
    def test_replay_deduplicates_and_keeps_currency_accounts_separate(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir()
            (output / "ledger.json").write_text("stale", encoding="utf-8")
            (output / "daily_snapshot.csv").write_text(
                "stale", encoding="utf-8"
            )
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "event_ledger",
                    "--input",
                    str(ROOT / "data" / "events.jsonl"),
                    "--output-dir",
                    str(output),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            with (output / "balances.csv").open(
                encoding="utf-8", newline=""
            ) as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(
                rows,
                [
                    {
                        "account_id": "acct-a",
                        "currency": "EUR",
                        "balance_cents": "400",
                        "event_count": "1",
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
            self.assertFalse((output / "ledger.json").exists())
            self.assertFalse((output / "daily_snapshot.csv").exists())
            with (output / "refunds_by_account.json").open(
                encoding="utf-8"
            ) as stream:
                self.assertEqual(json.load(stream), [])

    def test_refunds_credit_balances_and_are_grouped_by_account_currency(self):
        events = [
            {
                "event_id": "r-1",
                "account_id": "acct-a",
                "currency": "USD",
                "kind": "credit",
                "amount_cents": 1000,
                "occurred_at": "2025-02-01T09:00:00Z",
            },
            {
                "event_id": "r-2",
                "account_id": "acct-a",
                "currency": "USD",
                "kind": "refund",
                "amount_cents": 250,
                "occurred_at": "2025-02-01T10:00:00Z",
            },
            {
                "event_id": "r-3",
                "account_id": "acct-a",
                "currency": "USD",
                "kind": "refund",
                "amount_cents": 50,
                "occurred_at": "2025-02-02T10:00:00Z",
            },
            {
                "event_id": "r-4",
                "account_id": "acct-a",
                "currency": "EUR",
                "kind": "refund",
                "amount_cents": 30,
                "occurred_at": "2025-02-02T11:00:00Z",
            },
            {
                "event_id": "r-5",
                "account_id": "acct-b",
                "currency": "USD",
                "kind": "debit",
                "amount_cents": 10,
                "occurred_at": "2025-02-02T12:00:00Z",
            },
            {
                "event_id": "r-2",
                "account_id": "acct-a",
                "currency": "USD",
                "kind": "refund",
                "amount_cents": 9999,
                "occurred_at": "2025-02-03T10:00:00Z",
            },
        ]
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "events.jsonl"
            input_path.write_text(
                "".join(json.dumps(event) + "\n" for event in events),
                encoding="utf-8",
            )
            output = Path(directory) / "nested" / "out"
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "event_ledger",
                    "--input",
                    str(input_path),
                    "--output-dir",
                    str(output),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            with (output / "balances.csv").open(
                encoding="utf-8", newline=""
            ) as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(
                rows,
                [
                    {
                        "account_id": "acct-a",
                        "currency": "EUR",
                        "balance_cents": "30",
                        "event_count": "1",
                    },
                    {
                        "account_id": "acct-a",
                        "currency": "USD",
                        "balance_cents": "1300",
                        "event_count": "3",
                    },
                    {
                        "account_id": "acct-b",
                        "currency": "USD",
                        "balance_cents": "-10",
                        "event_count": "1",
                    },
                ],
            )
            self.assertFalse((output / "daily_snapshot.csv").exists())
            with (output / "refunds_by_account.json").open(
                encoding="utf-8"
            ) as stream:
                refunds = json.load(stream)
            self.assertEqual(
                refunds,
                [
                    {
                        "account_id": "acct-a",
                        "currency": "EUR",
                        "refund_count": 1,
                        "refund_cents": 30,
                    },
                    {
                        "account_id": "acct-a",
                        "currency": "USD",
                        "refund_count": 2,
                        "refund_cents": 300,
                    },
                ],
            )


if __name__ == "__main__":
    unittest.main()
