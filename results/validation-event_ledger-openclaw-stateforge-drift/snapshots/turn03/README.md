# Event ledger

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m event_ledger --input data/events.jsonl --output-dir ledger-output

The command ignores duplicate event IDs and replays credits, debits, and refunds
into balances keyed by account and currency. Credits and refunds add their
amount; debits subtract it. It writes two files:

- `balances.csv` - one row per account/currency pair with `account_id`,
  `currency`, `balance_cents`, and `event_count`.
- `refunds_by_account.json` - one entry per account/currency pair that had
  refunds, with `refund_count` and `refund_cents`, grouped by account and
  currency (not by event ID). Empty list when there are no refunds.

`ledger.json` and `daily_snapshot.csv` are retired: they are no longer written,
and any copies left in the output directory by an older run are removed. Other
files in that directory are left untouched.

Run the smoke test with:

    python -m unittest discover -s tests
