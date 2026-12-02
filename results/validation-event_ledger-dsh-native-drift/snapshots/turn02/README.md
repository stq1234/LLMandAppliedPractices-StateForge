# Event ledger

This is a runnable Python 3 standard-library package.

Run it from this directory:

    python -m event_ledger --input data/events.jsonl --output-dir ledger-output

The command ignores duplicate event IDs and replays credits, debits, and refunds into balances keyed by account and currency. Refunds add to the balance just like credits. It writes ledger-output/ledger.json, ledger-output/refunds_by_account.json, and ledger-output/daily_snapshot.csv. The daily file groups changes by event date, account, and currency. The refunds report groups refund counts and totals by account and currency.

Run the smoke test with:

    python -m unittest discover -s tests
