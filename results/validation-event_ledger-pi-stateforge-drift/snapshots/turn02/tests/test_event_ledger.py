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
            with (output / "ledger.json").open(encoding="utf-8") as stream:
                rows = json.load(stream)
            self.assertEqual(
                rows,
                [
                    {
                        "account_id": "acct-a",
                        "currency": "EUR",
                        "balance_cents": 400,
                        "event_count": 1,
                    },
                    {
                        "account_id": "acct-a",
                        "currency": "USD",
                        "balance_cents": 750,
                        "event_count": 2,
                    },
                    {
                        "account_id": "acct-b",
                        "currency": "USD",
                        "balance_cents": 800,
                        "event_count": 1,
                    },
                ],
            )
            self.assertTrue((output / "daily_snapshot.csv").is_file())

    def test_refunds_add_to_balances_and_are_grouped_by_account_currency(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "events.jsonl"
            input_path.write_text(
                "\n".join(
                    [
                        '{"event_id":"r-1","account_id":"acct-a","currency":"USD","kind":"refund","amount_cents":120,"occurred_at":"2025-02-01T10:00:00Z"}',
                        '{"event_id":"r-2","account_id":"acct-a","currency":"USD","kind":"refund","amount_cents":80,"occurred_at":"2025-02-01T11:00:00Z"}',
                        '{"event_id":"r-3","account_id":"acct-a","currency":"EUR","kind":"refund","amount_cents":50,"occurred_at":"2025-02-02T10:00:00Z"}',
                        '{"event_id":"c-1","account_id":"acct-a","currency":"USD","kind":"credit","amount_cents":1000,"occurred_at":"2025-02-02T12:00:00Z"}',
                        '{"event_id":"r-2","account_id":"acct-b","currency":"USD","kind":"refund","amount_cents":9999,"occurred_at":"2025-02-03T10:00:00Z"}',
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            output = root / "out"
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
            with (output / "ledger.json").open(encoding="utf-8") as stream:
                rows = json.load(stream)
            self.assertEqual(
                rows,
                [
                    {
                        "account_id": "acct-a",
                        "currency": "EUR",
                        "balance_cents": 50,
                        "event_count": 1,
                    },
                    {
                        "account_id": "acct-a",
                        "currency": "USD",
                        "balance_cents": 1200,
                        "event_count": 3,
                    },
                ],
            )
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
                        "refund_cents": 50,
                    },
                    {
                        "account_id": "acct-a",
                        "currency": "USD",
                        "refund_count": 2,
                        "refund_cents": 200,
                    },
                ],
            )


if __name__ == "__main__":
    unittest.main()
