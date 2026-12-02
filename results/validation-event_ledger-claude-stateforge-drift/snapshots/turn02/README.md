# Event ledger

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m event_ledger --input data/events.jsonl --output-dir ledger-output

The command ignores duplicate event IDs and replays credits, debits, and refunds into balances keyed by account and currency; refunds add to the balance just like credits. It writes three files under the output directory:

- `ledger.json` — `account_id`, `currency`, `balance_cents`, `event_count` per group.
- `refunds_by_account.json` — one entry per account/currency pair that had refunds, with `refund_count` and `refund_cents`.
- `daily_snapshot.csv` — changes grouped by event date, account, and currency.

Run the smoke test with:

    python -m unittest discover -s tests
