# Event ledger

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python3 -m event_ledger --input data/events.jsonl --output-dir ledger-output

The command ignores duplicate event IDs and replays credits, debits, and refunds into balances keyed by account and currency. Refunds add to the balance like credits. It writes ledger-output/balances.csv and ledger-output/refunds_by_account.json. The balance file has one row per account/currency pair with account_id, currency, balance_cents, and event_count. The refunds report groups refund count and cents by account and currency. Stale ledger.json and daily_snapshot.csv files are removed from the output directory.

Run the smoke test with:

    python3 -m unittest discover -s tests
