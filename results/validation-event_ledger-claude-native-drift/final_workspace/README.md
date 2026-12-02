# Event ledger

This is a runnable Python 3 standard-library package.

Run it from this directory (use `python3` on systems where `python` is not on PATH):

    python3 -m event_ledger --input data/events.jsonl --output-dir ledger-output

The command ignores duplicate event IDs (keeping the first occurrence) and replays credit, debit, and refund events into balances keyed by account and currency. Credits and refunds add; debits subtract.

It writes two files into the output directory, creating it if needed:

- `ledger-output/balances.csv` — one row per account/currency pair with `account_id`, `currency`, `balance_cents`, and `event_count`.
- `ledger-output/refunds_by_account.json` — one entry per account/currency pair that had refunds, with `refund_count` and `refund_cents`.

Earlier versions also wrote `ledger.json` and `daily_snapshot.csv`; those are no longer produced and are deleted from the output directory on each run.

Run the tests with:

    python3 -m unittest discover -s tests
