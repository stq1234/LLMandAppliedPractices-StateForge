import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from event_ledger.aggregate import (
    account_balances,
    daily_balances,
    refunds_by_account,
)
from event_ledger.events import load_events, signed_cents


def make_event(event_id, **overrides):
    event = {
        "event_id": event_id,
        "account_id": "acct-a",
        "currency": "USD",
        "kind": "credit",
        "amount_cents": 100,
        "occurred_at": "2025-01-01T10:00:00Z",
    }
    event.update(overrides)
    return event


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
                        "balance_cents": 950,
                        "event_count": 4,
                    },
                    {
                        "account_id": "acct-b",
                        "currency": "EUR",
                        "balance_cents": 50,
                        "event_count": 1,
                    },
                    {
                        "account_id": "acct-b",
                        "currency": "USD",
                        "balance_cents": 800,
                        "event_count": 1,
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
                            "refund_cents": 200,
                        },
                        {
                            "account_id": "acct-b",
                            "currency": "EUR",
                            "refund_count": 1,
                            "refund_cents": 50,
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
                    {
                        "date": "2025-01-03",
                        "account_id": "acct-a",
                        "currency": "USD",
                        "balance_cents": "125",
                    },
                    {
                        "date": "2025-01-04",
                        "account_id": "acct-a",
                        "currency": "USD",
                        "balance_cents": "75",
                    },
                    {
                        "date": "2025-01-04",
                        "account_id": "acct-b",
                        "currency": "EUR",
                        "balance_cents": "50",
                    },
                ],
            )


class UnitTests(unittest.TestCase):
    def test_signed_cents_credit_debit_and_refund(self):
        self.assertEqual(signed_cents(make_event("e", kind="credit", amount_cents=5)), 5)
        self.assertEqual(signed_cents(make_event("e", kind="debit", amount_cents=5)), -5)
        self.assertEqual(signed_cents(make_event("e", kind="refund", amount_cents=5)), 5)

    def test_refund_adds_to_balance_like_credit(self):
        events = [
            make_event("1", amount_cents=1000),
            make_event("2", kind="debit", amount_cents=400),
            make_event("3", kind="refund", amount_cents=150),
        ]
        self.assertEqual(
            account_balances(events),
            [
                {
                    "account_id": "acct-a",
                    "currency": "USD",
                    "balance_cents": 750,
                    "event_count": 3,
                }
            ],
        )

    def test_refunds_by_account_groups_by_account_and_currency(self):
        events = [
            make_event("1", kind="refund", amount_cents=50),
            make_event("2", kind="refund", amount_cents=70),
            make_event("3", kind="credit", amount_cents=70, currency="EUR"),
            make_event("4", kind="refund", amount_cents=30, account_id="acct-b"),
            make_event("5", kind="debit", amount_cents=10, account_id="acct-c"),
        ]
        self.assertEqual(
            refunds_by_account(events),
            [
                {
                    "account_id": "acct-a",
                    "currency": "USD",
                    "refund_count": 2,
                    "refund_cents": 120,
                },
                {
                    "account_id": "acct-b",
                    "currency": "USD",
                    "refund_count": 1,
                    "refund_cents": 30,
                },
            ],
        )

    def test_refunds_by_account_is_empty_without_refunds(self):
        self.assertEqual(
            refunds_by_account([make_event("1", kind="credit")]), []
        )

    def test_balances_group_by_account_and_currency(self):
        events = [
            make_event("1", currency="USD", amount_cents=700),
            make_event("2", currency="USD", kind="debit", amount_cents=200),
            make_event("3", currency="EUR", account_id="acct-b", amount_cents=90),
        ]
        self.assertEqual(
            account_balances(events),
            [
                {
                    "account_id": "acct-a",
                    "currency": "USD",
                    "balance_cents": 500,
                    "event_count": 2,
                },
                {
                    "account_id": "acct-b",
                    "currency": "EUR",
                    "balance_cents": 90,
                    "event_count": 1,
                },
            ],
        )

    def test_daily_balances_use_event_date(self):
        events = [
            make_event("1", amount_cents=300, occurred_at="2025-02-01T23:59:59Z"),
            make_event("2", kind="debit", amount_cents=100,
                       occurred_at="2025-02-01T00:00:00Z"),
            make_event("3", amount_cents=50, occurred_at="2025-02-02T12:00:00Z"),
        ]
        self.assertEqual(
            daily_balances(events),
            [
                {"date": "2025-02-01", "account_id": "acct-a", "currency": "USD",
                 "balance_cents": 200},
                {"date": "2025-02-02", "account_id": "acct-a", "currency": "USD",
                 "balance_cents": 50},
            ],
        )


class LoadEventsTests(unittest.TestCase):
    def load_lines(self, *events):
        directory = tempfile.mkdtemp()
        path = Path(directory) / "events.jsonl"
        path.write_text(
            "\n".join(json.dumps(event) for event in events) + "\n",
            encoding="utf-8",
        )
        return load_events(path)

    def test_duplicate_event_id_keeps_first_occurrence(self):
        events = self.load_lines(
            make_event("dup", amount_cents=111),
            make_event("dup", amount_cents=999, account_id="acct-z"),
            make_event("other", amount_cents=5),
        )
        self.assertEqual([e["event_id"] for e in events], ["dup", "other"])
        self.assertEqual(events[0]["amount_cents"], 111)

    def test_blank_lines_are_skipped(self):
        directory = tempfile.mkdtemp()
        path = Path(directory) / "events.jsonl"
        path.write_text(
            "\n" + json.dumps(make_event("e1")) + "\n\n", encoding="utf-8"
        )
        self.assertEqual(len(load_events(path)), 1)

    def assert_rejects(self, event):
        with self.assertRaises(ValueError):
            self.load_lines(event)

    def test_rejects_non_positive_amounts(self):
        self.assert_rejects(make_event("e", amount_cents=0))
        self.assert_rejects(make_event("e", amount_cents=-10))

    def test_rejects_non_integer_amounts(self):
        self.assert_rejects(make_event("e", amount_cents=1.5))
        self.assert_rejects(make_event("e", amount_cents="100"))
        self.assert_rejects(make_event("e", amount_cents=True))

    def test_rejects_unknown_kind(self):
        self.assert_rejects(make_event("e", kind="transfer"))

    def test_rejects_missing_fields(self):
        event = make_event("e")
        del event["currency"]
        self.assert_rejects(event)

    def test_rejects_bad_occurred_at(self):
        self.assert_rejects(make_event("e", occurred_at="not-a-date"))

    def test_rejects_invalid_json(self):
        directory = tempfile.mkdtemp()
        path = Path(directory) / "events.jsonl"
        path.write_text("{oops\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            load_events(path)


if __name__ == "__main__":
    unittest.main()
