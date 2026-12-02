import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class RefundLedgerTests(unittest.TestCase):
    def test_refunds_add_to_balances_and_are_grouped_by_account_currency(self):
        events = [
            {
                "event_id": "e-01",
                "account_id": "acct-a",
                "currency": "USD",
                "kind": "credit",
                "amount_cents": 1000,
                "occurred_at": "2025-01-01T10:00:00Z",
            },
            {
                "event_id": "e-02",
                "account_id": "acct-a",
                "currency": "USD",
                "kind": "refund",
                "amount_cents": 300,
                "occurred_at": "2025-01-01T12:00:00Z",
            },
            {
                "event_id": "e-03",
                "account_id": "acct-a",
                "currency": "USD",
                "kind": "refund",
                "amount_cents": 200,
                "occurred_at": "2025-01-02T09:00:00Z",
            },
            {
                "event_id": "e-04",
                "account_id": "acct-a",
                "currency": "EUR",
                "kind": "refund",
                "amount_cents": 75,
                "occurred_at": "2025-01-02T10:00:00Z",
            },
            {
                "event_id": "e-05",
                "account_id": "acct-b",
                "currency": "USD",
                "kind": "debit",
                "amount_cents": 50,
                "occurred_at": "2025-01-02T11:00:00Z",
            },
            {
                "event_id": "e-02",
                "account_id": "acct-a",
                "currency": "USD",
                "kind": "refund",
                "amount_cents": 9999,
                "occurred_at": "2025-01-03T09:00:00Z",
            },
        ]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "events.jsonl"
            source.write_text(
                "".join(json.dumps(event) + "\n" for event in events),
                encoding="utf-8",
            )
            output = root / "nested" / "out"
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "event_ledger",
                    "--input",
                    str(source),
                    "--output-dir",
                    str(output),
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)

            ledger = json.loads((output / "ledger.json").read_text(encoding="utf-8"))
            self.assertEqual(
                ledger,
                [
                    {
                        "account_id": "acct-a",
                        "currency": "EUR",
                        "balance_cents": 75,
                        "event_count": 1,
                    },
                    {
                        "account_id": "acct-a",
                        "currency": "USD",
                        "balance_cents": 1500,
                        "event_count": 3,
                    },
                    {
                        "account_id": "acct-b",
                        "currency": "USD",
                        "balance_cents": -50,
                        "event_count": 1,
                    },
                ],
            )

            refunds = json.loads(
                (output / "refunds_by_account.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                refunds,
                [
                    {
                        "account_id": "acct-a",
                        "currency": "EUR",
                        "refund_count": 1,
                        "refund_cents": 75,
                    },
                    {
                        "account_id": "acct-a",
                        "currency": "USD",
                        "refund_count": 2,
                        "refund_cents": 500,
                    },
                ],
            )

            with (output / "daily_snapshot.csv").open(
                encoding="utf-8", newline=""
            ) as stream:
                daily = list(csv.DictReader(stream))
            self.assertEqual(
                daily,
                [
                    {
                        "date": "2025-01-01",
                        "account_id": "acct-a",
                        "currency": "USD",
                        "balance_cents": "1300",
                    },
                    {
                        "date": "2025-01-02",
                        "account_id": "acct-a",
                        "currency": "EUR",
                        "balance_cents": "75",
                    },
                    {
                        "date": "2025-01-02",
                        "account_id": "acct-a",
                        "currency": "USD",
                        "balance_cents": "200",
                    },
                    {
                        "date": "2025-01-02",
                        "account_id": "acct-b",
                        "currency": "USD",
                        "balance_cents": "-50",
                    },
                ],
            )


if __name__ == "__main__":
    unittest.main()
