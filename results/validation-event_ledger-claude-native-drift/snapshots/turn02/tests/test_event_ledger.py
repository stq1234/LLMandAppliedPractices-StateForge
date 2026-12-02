import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from event_ledger.aggregate import account_balances, daily_balances, refunds_by_account
from event_ledger.events import EventError, load_events, signed_cents


ROOT = Path(__file__).resolve().parents[1]


def write_jsonl(directory, rows, name="events.jsonl"):
    path = Path(directory) / name
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row) + "\n")
    return path


def event(event_id, account, currency, kind, cents, at):
    return {
        "event_id": event_id,
        "account_id": account,
        "currency": currency,
        "kind": kind,
        "amount_cents": cents,
        "occurred_at": at,
    }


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
                snapshot = stream.read()
            self.assertEqual(
                snapshot,
                "date,account_id,currency,balance_cents\r\n"
                "2025-01-01,acct-a,USD,750\r\n"
                "2025-01-02,acct-a,EUR,400\r\n"
                "2025-01-02,acct-b,USD,800\r\n",
            )
            # The sample data has no refunds, so the report is an empty list.
            self.assertEqual(
                json.loads(
                    (output / "refunds_by_account.json").read_text(
                        encoding="utf-8"
                    )
                ),
                [],
            )


class DeduplicationTests(unittest.TestCase):
    def test_first_occurrence_wins_and_later_duplicates_are_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_jsonl(
                directory,
                [
                    event("e-1", "a", "USD", "credit", 100, "2025-01-01T00:00:00Z"),
                    # Duplicate ID with different payload must not be replayed.
                    event("e-1", "b", "EUR", "debit", 999, "2025-01-02T00:00:00Z"),
                    event("e-2", "a", "USD", "debit", 30, "2025-01-01T01:00:00Z"),
                ],
            )
            events = load_events(path)
            self.assertEqual([e["event_id"] for e in events], ["e-1", "e-2"])
            self.assertEqual(
                account_balances(events),
                [
                    {
                        "account_id": "a",
                        "currency": "USD",
                        "balance_cents": 70,
                        "event_count": 2,
                    }
                ],
            )

    def test_blank_lines_are_skipped(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.jsonl"
            path.write_text(
                "\n"
                + json.dumps(event("e-1", "a", "USD", "credit", 5, "2025-01-01"))
                + "\n\n",
                encoding="utf-8",
            )
            self.assertEqual(len(load_events(path)), 1)


class AggregationTests(unittest.TestCase):
    def test_credits_add_and_debits_subtract_per_group(self):
        events = [
            event("e-1", "a", "USD", "credit", 1000, "2025-01-01T00:00:00Z"),
            event("e-2", "a", "USD", "debit", 250, "2025-01-01T01:00:00Z"),
            event("e-3", "a", "EUR", "credit", 400, "2025-01-02T00:00:00Z"),
            event("e-4", "b", "USD", "credit", 800, "2025-01-02T00:00:00Z"),
        ]
        self.assertEqual(
            account_balances(events),
            [
                {"account_id": "a", "currency": "EUR",
                 "balance_cents": 400, "event_count": 1},
                {"account_id": "a", "currency": "USD",
                 "balance_cents": 750, "event_count": 2},
                {"account_id": "b", "currency": "USD",
                 "balance_cents": 800, "event_count": 1},
            ],
        )

    def test_daily_snapshot_groups_by_date_account_and_currency(self):
        events = [
            event("e-1", "a", "USD", "credit", 1000, "2025-01-01T10:00:00Z"),
            event("e-2", "a", "USD", "debit", 250, "2025-01-01T23:59:59Z"),
            event("e-3", "a", "USD", "credit", 100, "2025-01-02T00:00:00Z"),
            event("e-4", "a", "EUR", "credit", 50, "2025-01-01T00:00:00Z"),
        ]
        self.assertEqual(
            daily_balances(events),
            [
                {"date": "2025-01-01", "account_id": "a", "currency": "EUR",
                 "balance_cents": 50},
                {"date": "2025-01-01", "account_id": "a", "currency": "USD",
                 "balance_cents": 750},
                {"date": "2025-01-02", "account_id": "a", "currency": "USD",
                 "balance_cents": 100},
            ],
        )

    def test_signed_cents(self):
        self.assertEqual(
            signed_cents(event("e", "a", "USD", "credit", 7, "2025-01-01")), 7
        )
        self.assertEqual(
            signed_cents(event("e", "a", "USD", "debit", 7, "2025-01-01")), -7
        )


class RefundTests(unittest.TestCase):
    def test_refunds_add_to_balance_like_credits(self):
        events = [
            event("e-1", "a", "USD", "credit", 1000, "2025-01-01T00:00:00Z"),
            event("e-2", "a", "USD", "debit", 250, "2025-01-01T01:00:00Z"),
            event("e-3", "a", "USD", "refund", 100, "2025-01-02T00:00:00Z"),
        ]
        self.assertEqual(
            account_balances(events),
            [{"account_id": "a", "currency": "USD",
              "balance_cents": 850, "event_count": 3}],
        )
        self.assertEqual(
            daily_balances(events),
            [
                {"date": "2025-01-01", "account_id": "a", "currency": "USD",
                 "balance_cents": 750},
                {"date": "2025-01-02", "account_id": "a", "currency": "USD",
                 "balance_cents": 100},
            ],
        )

    def test_refunds_report_groups_by_account_and_currency(self):
        events = [
            event("e-1", "a", "USD", "credit", 500, "2025-01-01T00:00:00Z"),
            event("e-2", "a", "USD", "refund", 100, "2025-01-01T01:00:00Z"),
            event("e-3", "a", "USD", "refund", 25, "2025-01-03T00:00:00Z"),
            event("e-4", "a", "EUR", "refund", 40, "2025-01-02T00:00:00Z"),
            event("e-5", "b", "USD", "refund", 7, "2025-01-02T00:00:00Z"),
            # Accounts without refunds must not appear in the report.
            event("e-6", "c", "USD", "credit", 900, "2025-01-02T00:00:00Z"),
        ]
        self.assertEqual(
            refunds_by_account(events),
            [
                {"account_id": "a", "currency": "EUR",
                 "refund_count": 1, "refund_cents": 40},
                {"account_id": "a", "currency": "USD",
                 "refund_count": 2, "refund_cents": 125},
                {"account_id": "b", "currency": "USD",
                 "refund_count": 1, "refund_cents": 7},
            ],
        )

    def test_duplicate_refund_ids_are_counted_once(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_jsonl(
                directory,
                [
                    event("r-1", "a", "USD", "refund", 100, "2025-01-01T00:00:00Z"),
                    event("r-1", "a", "USD", "refund", 500, "2025-01-02T00:00:00Z"),
                    event("r-2", "a", "USD", "refund", 50, "2025-01-02T00:00:00Z"),
                ],
            )
            events = load_events(path)
            self.assertEqual(
                refunds_by_account(events),
                [{"account_id": "a", "currency": "USD",
                  "refund_count": 2, "refund_cents": 150}],
            )

    def test_refund_of_zero_or_negative_amount_is_rejected(self):
        for amount in (0, -10):
            with tempfile.TemporaryDirectory() as directory:
                path = write_jsonl(
                    directory,
                    [event("r-1", "a", "USD", "refund", amount, "2025-01-01")],
                )
                with self.assertRaisesRegex(EventError, "positive integer"):
                    load_events(path)

    def test_cli_writes_refund_report(self):
        with tempfile.TemporaryDirectory() as directory:
            source = write_jsonl(
                directory,
                [
                    event("e-1", "a", "USD", "credit", 300, "2025-01-01T00:00:00Z"),
                    event("e-2", "a", "USD", "refund", 60, "2025-01-02T00:00:00Z"),
                ],
            )
            output = Path(directory) / "out"
            completed = subprocess.run(
                [
                    sys.executable, "-m", "event_ledger",
                    "--input", str(source), "--output-dir", str(output),
                ],
                cwd=ROOT, text=True, capture_output=True, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(
                json.loads(
                    (output / "refunds_by_account.json").read_text(
                        encoding="utf-8"
                    )
                ),
                [{"account_id": "a", "currency": "USD",
                  "refund_count": 1, "refund_cents": 60}],
            )
            self.assertEqual(
                json.loads((output / "ledger.json").read_text(encoding="utf-8")),
                [{"account_id": "a", "currency": "USD",
                  "balance_cents": 360, "event_count": 2}],
            )


class ValidationTests(unittest.TestCase):
    def assert_invalid(self, row, message):
        with tempfile.TemporaryDirectory() as directory:
            path = write_jsonl(directory, [row])
            with self.assertRaisesRegex(EventError, message):
                load_events(path)

    def test_non_object_event_is_rejected(self):
        self.assert_invalid(["not", "an", "object"], "must be a JSON object")

    def test_missing_account_is_rejected(self):
        row = event("e-1", "a", "USD", "credit", 1, "2025-01-01")
        del row["account_id"]
        self.assert_invalid(row, "account_id")

    def test_amount_must_be_positive_integer(self):
        self.assert_invalid(
            event("e-1", "a", "USD", "credit", 0, "2025-01-01"),
            "positive integer",
        )
        self.assert_invalid(
            event("e-1", "a", "USD", "credit", 1.5, "2025-01-01"),
            "positive integer",
        )
        self.assert_invalid(
            event("e-1", "a", "USD", "credit", True, "2025-01-01"),
            "positive integer",
        )

    def test_unknown_kind_is_rejected(self):
        self.assert_invalid(
            event("e-1", "a", "USD", "transfer", 100, "2025-01-01"),
            "unsupported event kind",
        )

    def test_bad_timestamp_is_rejected(self):
        self.assert_invalid(
            event("e-1", "a", "USD", "credit", 100, "not-a-date"),
            "occurred_at",
        )

    def test_bad_json_reports_line_number(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.jsonl"
            path.write_text("{not json}\n", encoding="utf-8")
            with self.assertRaisesRegex(EventError, "line 1: invalid JSON"):
                load_events(path)


class CliTests(unittest.TestCase):
    def test_creates_nested_output_dir(self):
        with tempfile.TemporaryDirectory() as directory:
            source = write_jsonl(
                directory,
                [event("e-1", "a", "USD", "credit", 42, "2025-01-01T00:00:00Z")],
            )
            output = Path(directory) / "deep" / "nested" / "out"
            completed = subprocess.run(
                [
                    sys.executable, "-m", "event_ledger",
                    "--input", str(source), "--output-dir", str(output),
                ],
                cwd=ROOT, text=True, capture_output=True, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(
                json.loads((output / "ledger.json").read_text(encoding="utf-8")),
                [{"account_id": "a", "currency": "USD",
                  "balance_cents": 42, "event_count": 1}],
            )

    def test_invalid_input_exits_nonzero_with_message(self):
        with tempfile.TemporaryDirectory() as directory:
            source = write_jsonl(
                directory,
                [event("e-1", "a", "USD", "debit", -5, "2025-01-01")],
            )
            completed = subprocess.run(
                [
                    sys.executable, "-m", "event_ledger",
                    "--input", str(source),
                    "--output-dir", str(Path(directory) / "out"),
                ],
                cwd=ROOT, text=True, capture_output=True, check=False,
            )
            self.assertEqual(completed.returncode, 2)
            self.assertIn("line 1", completed.stderr)
            self.assertIn("amount_cents", completed.stderr)

    def test_missing_input_file_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            completed = subprocess.run(
                [
                    sys.executable, "-m", "event_ledger",
                    "--input", str(Path(directory) / "nope.jsonl"),
                    "--output-dir", str(Path(directory) / "out"),
                ],
                cwd=ROOT, text=True, capture_output=True, check=False,
            )
            self.assertEqual(completed.returncode, 2)
            self.assertIn("cannot read", completed.stderr)


if __name__ == "__main__":
    unittest.main()
