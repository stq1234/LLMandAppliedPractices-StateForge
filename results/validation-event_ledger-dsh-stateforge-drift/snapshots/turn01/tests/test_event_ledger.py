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
            self.assertTrue((output / "daily_snapshot.csv").is_file())
            with (output / "daily_snapshot.csv").open(
                encoding="utf-8", newline=""
            ) as stream:
                daily_rows = list(csv.DictReader(stream))
            self.assertEqual(
                daily_rows,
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


if __name__ == "__main__":
    unittest.main()
