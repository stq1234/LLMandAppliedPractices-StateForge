# Event ledger

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python3 -m event_ledger --input data/events.jsonl --output-dir ledger-output

The command ignores duplicate event IDs and replays credits, debits, and refunds into balances keyed by account and currency. Refunds add to the balance like credits. It writes ledger-output/balances.csv and ledger-output/refunds_by_account.json. The balances file has one row per account and currency pair with account_id, currency, balance_cents, and event_count. The refunds report contains a refund_count and refund_cents for each account and currency pair that had refunds. Any stale ledger.json or daily_snapshot.csv in the output directory is removed.

Run the smoke test with:

    python3 -m unittest discover -s tests
