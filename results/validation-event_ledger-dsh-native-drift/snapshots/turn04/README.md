# Event ledger

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python3 -m event_ledger --input data/events.jsonl --output-dir ledger-output

The command ignores duplicate event IDs and replays credits, debits, and refunds into balances keyed by account and currency. Refunds add to the balance just like credits. It writes ledger-output/balances.csv with one row per account/currency pair and ledger-output/refunds_by_account.json with refund counts and totals grouped by account and currency. Any stale ledger-output/ledger.json or ledger-output/daily_snapshot.csv files are removed.

Run the smoke test with:

    python3 -m unittest discover -s tests
