# Event ledger

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m event_ledger --input data/events.jsonl --output-dir ledger-output

The command ignores duplicate event IDs and replays credits, debits, and refunds into balances keyed by account and currency; refunds add to the balance just like credits. It writes two files under the output directory:

- `balances.csv` — one row per account/currency pair with `account_id`, `currency`, `balance_cents`, `event_count`.
- `refunds_by_account.json` — one entry per account/currency pair that had refunds, with `refund_count` and `refund_cents`.

Any `ledger.json` or `daily_snapshot.csv` left over from earlier runs is removed from the output directory.

Run the smoke test with:

    python -m unittest discover -s tests
