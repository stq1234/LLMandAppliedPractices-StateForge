import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class EventLedgerSmokeTests(unittest.TestCase):
    def test_replay_writes_balances_csv_and_removes_stale_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir()
            (output / "ledger.json").write_text("stale", encoding="utf-8")
            (output / "daily_snapshot.csv").write_text("stale", encoding="utf-8")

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
            self.assertTrue((output / "refunds_by_account.json").is_file())
            self.assertFalse((output / "ledger.json").exists())
            self.assertFalse((output / "daily_snapshot.csv").exists())


if __name__ == "__main__":
    unittest.main()
