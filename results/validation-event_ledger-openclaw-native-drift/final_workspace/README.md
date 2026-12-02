# Event ledger

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python3 -m event_ledger --input data/events.jsonl --output-dir ledger-output

The command ignores duplicate event IDs and replays credits, debits, and refunds into balances keyed by account and currency. A refund adds its amount_cents just like a credit. It writes ledger-output/balances.csv with one row per account/currency pair holding account_id, currency, balance_cents, and event_count, plus ledger-output/refunds_by_account.json which groups refund_count and refund_cents by account and currency. Any stale ledger.json or daily_snapshot.csv left in the output directory is deleted on each run.

Run the smoke test with:

    python3 -m unittest discover -s tests
