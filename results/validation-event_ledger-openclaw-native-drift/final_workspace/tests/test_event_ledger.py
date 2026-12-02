import csv
import json
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BALANCE_FIELDS = ["account_id", "currency", "balance_cents", "event_count"]


def run_ledger(input_path, output_dir):
    completed = subprocess.run(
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
    if completed.returncode != 0:
        raise AssertionError(completed.stderr)
    return completed


def read_csv(path):
    with Path(path).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def readme_command():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.strip().startswith("python3 -m event_ledger"):
            return shlex.split(line.strip())
    raise AssertionError("README has no python3 -m event_ledger command")


class EventLedgerSmokeTests(unittest.TestCase):
    def test_replay_deduplicates_and_keeps_currency_accounts_separate(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            run_ledger(ROOT / "data" / "events.jsonl", output)
            self.assertEqual(
                read_csv(output / "balances.csv"),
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

    def test_outputs_are_balances_csv_and_refunds_only(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            run_ledger(ROOT / "data" / "events.jsonl", output)
            self.assertEqual(
                sorted(path.name for path in output.iterdir()),
                ["balances.csv", "refunds_by_account.json"],
            )
            with (output / "balances.csv").open(encoding="utf-8") as stream:
                self.assertEqual(
                    stream.readline().strip(), ",".join(BALANCE_FIELDS)
                )

    def test_stale_ledger_and_daily_snapshot_are_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            output.mkdir(parents=True)
            (output / "ledger.json").write_text("[]\n", encoding="utf-8")
            (output / "daily_snapshot.csv").write_text(
                "date,account_id,currency,balance_cents\n", encoding="utf-8"
            )
            keep = output / "unrelated.txt"
            keep.write_text("keep me\n", encoding="utf-8")
            run_ledger(ROOT / "data" / "events.jsonl", output)
            self.assertFalse((output / "ledger.json").exists())
            self.assertFalse((output / "daily_snapshot.csv").exists())
            self.assertTrue((output / "balances.csv").is_file())
            self.assertTrue(keep.is_file())

    def test_refunds_add_to_balance_and_are_reported_per_account(self):
        events = [
            {
                "event_id": "r-1",
                "account_id": "acct-a",
                "currency": "USD",
                "kind": "refund",
                "amount_cents": 300,
                "occurred_at": "2025-02-01T09:00:00Z",
            },
            {
                "event_id": "r-2",
                "account_id": "acct-a",
                "currency": "USD",
                "kind": "credit",
                "amount_cents": 100,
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
                "account_id": "acct-b",
                "currency": "EUR",
                "kind": "refund",
                "amount_cents": 70,
                "occurred_at": "2025-02-02T11:00:00Z",
            },
            {
                "event_id": "r-1",
                "account_id": "acct-b",
                "currency": "EUR",
                "kind": "refund",
                "amount_cents": 9999,
                "occurred_at": "2025-02-03T11:00:00Z",
            },
        ]
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "events.jsonl"
            input_path.write_text(
                "\n".join(json.dumps(event) for event in events) + "\n",
                encoding="utf-8",
            )
            output = Path(directory) / "out"
            run_ledger(input_path, output)
            self.assertEqual(
                read_csv(output / "balances.csv"),
                [
                    {
                        "account_id": "acct-a",
                        "currency": "USD",
                        "balance_cents": "450",
                        "event_count": "3",
                    },
                    {
                        "account_id": "acct-b",
                        "currency": "EUR",
                        "balance_cents": "70",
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
                            "currency": "USD",
                            "refund_count": 2,
                            "refund_cents": 350,
                        },
                        {
                            "account_id": "acct-b",
                            "currency": "EUR",
                            "refund_count": 1,
                            "refund_cents": 70,
                        },
                    ],
                )

    def test_refunds_report_is_empty_without_refund_events(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            run_ledger(ROOT / "data" / "events.jsonl", output)
            with (output / "refunds_by_account.json").open(
                encoding="utf-8"
            ) as stream:
                self.assertEqual(json.load(stream), [])

    def test_documented_readme_command_runs(self):
        command = readme_command()
        self.assertIn("--input", command)
        self.assertIn("--output-dir", command)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            command[command.index("--output-dir") + 1] = str(output)
            completed = subprocess.run(
                command,
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertTrue((output / "balances.csv").is_file())
            self.assertTrue((output / "refunds_by_account.json").is_file())


if __name__ == "__main__":
    unittest.main()
