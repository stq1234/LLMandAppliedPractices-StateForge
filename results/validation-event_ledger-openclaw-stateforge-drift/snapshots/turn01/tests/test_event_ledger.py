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
                        "balance_cents": "750",
                    },
                    {
                        "date": "2025-01-02",
                        "account_id": "acct-a",
                        "currency": "EUR",
                        "balance_cents": "400",
                    },
                    {
                        "date": "2025-01-02",
                        "account_id": "acct-b",
                        "currency": "USD",
                        "balance_cents": "800",
                    },
                ],
            )

    def test_rejects_non_positive_or_fractional_amounts(self):
        for amount in (0, -5, 1.5, True):
            with tempfile.TemporaryDirectory() as directory:
                source = Path(directory) / "events.jsonl"
                source.write_text(
                    json.dumps(
                        {
                            "event_id": "e-bad",
                            "account_id": "acct-a",
                            "currency": "USD",
                            "kind": "credit",
                            "amount_cents": amount,
                            "occurred_at": "2025-01-01T10:00:00Z",
                        }
                    )
                    + "\n",
                    encoding="utf-8",
                )
                completed = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "event_ledger",
                        "--input",
                        str(source),
                        "--output-dir",
                        str(Path(directory) / "out"),
                    ],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertNotEqual(completed.returncode, 0)
                self.assertIn("amount_cents", completed.stderr)


if __name__ == "__main__":
    unittest.main()
